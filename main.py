"""Remote İş Botu — Polonya'dan / Türkiye'den uzaktan yapılabilen işler + Varşova'da Lehçe istemeyen işler.

  python main.py                       # tam çalışma: topla → ele → AI ile puanla → Telegram
  python main.py --dry-run             # Telegram'a gönderme, hafızayı kaydetme
  python main.py --no-browser --no-jobspy --max-minutes 20   # sadece API kaynakları (hızlı deneme)
  python main.py --send-only           # taramadan kuyruktakileri gönder
  python main.py --dump ilanlar.jsonl  # puanlanan her ilanı dosyaya yaz (ayar için)

Kaynak sırası (hızlıdan yavaşa):
  1. İş panoları (Remotive, RemoteOK, Himalayas, Jobicy, WWR...)  — taranacak_siteler/is_panolari.json
  2. Şirket ATS'leri (Greenhouse, Lever, Ashby, Workable...)       — taranacak_siteler/sirketler.json
  3. LinkedIn / Indeed aramaları (python-jobspy)                   — taranacak_siteler/arama_sorgulari.json
  4. Gerçek Chrome ile site/kariyer sayfaları (ALgpt tarayıcısı)    — taranacak_siteler/tarayici_linkleri.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta

import requests

import filtreler as F
from config import (ATS_ESZAMANLI, ATS_KESIF_LIMIT, ATS_KESIF_TEKRAR_GUN, GUNLUK_LIMIT, ILAN_MAX_YAS_GUN,
                    JOBSPY_SAAT, JOBSPY_SONUC, KUYRUK_TTL_GUN, MIN_AI_ANLAMSAL, MIN_AI_OKUMA, MIN_PUAN,
                    PLATFORM_HATIRLATMA_GUN, PUBLIC_LOG,
                    SEEN_TTL_DAYS, SENT_TTL_DAYS, SITE_KLASORU)
from notifier import Telegram
from state import JobState, canonical_url

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def oku(ad: str):
    with open(os.path.join(SITE_KLASORU, ad), encoding="utf-8") as f:
        return json.load(f)


def log(msg: str):
    print(msg, flush=True)


class Bot:
    def __init__(self, args):
        self.args = args
        self.t0 = time.monotonic()
        self.deadline = self.t0 + args.max_minutes * 60
        self.state = JobState(seen_ttl_days=SEEN_TTL_DAYS, sent_ttl_days=SENT_TTL_DAYS)
        self.tg = Telegram(self.state, dry_run=args.dry_run)
        self.adaylar: dict[str, dict] = {}
        self.stats = defaultdict(Counter)
        self.ret = Counter()
        self.lock = threading.Lock()
        self._tls = threading.local()
        self.yas_siniri = (date.today() - timedelta(days=ILAN_MAX_YAS_GUN)).isoformat()

    def kalan_dk(self) -> float:
        return (self.deadline - time.monotonic()) / 60

    def session(self) -> requests.Session:
        if not hasattr(self._tls, "s"):
            self._tls.s = requests.Session()
        return self._tls.s

    # ------------------------------------------------------------------
    def isle(self, job: dict, kaynak: str, mark_seen: bool = False, seen_kontrol: bool = True) -> bool:
        """Tek ilanı kurallardan geçirir; uygunsa aday listesine ekler."""
        st = self.stats[kaynak]
        st["ilan"] += 1
        url = (job.get("url") or "").strip()
        title = (job.get("title") or "").strip()
        if not url or not title or F.title_prefilter(title) or len(title) > 200:
            st["başlık"] += 1
            return False
        key = canonical_url(url)
        with self.lock:
            if key in self.adaylar or (seen_kontrol and self.state.is_seen(url)):
                st["görülmüş"] += 1
                return False
        if job.get("date_posted") and job["date_posted"][:10] < self.yas_siniri:
            st["eski"] += 1
            return False
        kova, sebep = F.konum_karari(job)
        if not kova:
            st["konum"] += 1
            self.ret[sebep.split(" (")[0][:40]] += 1
            return False
        if job.get("_detay") and not job.get("description"):  # SmartRecruiters: açıklama ayrı istekte
            try:
                from kaynaklar.ats import smartrecruiters_detay

                job["description"] = smartrecruiters_detay(self.session(), job)
            except Exception:
                pass
        sebep = F.hard_reject(job, kova)
        if sebep:
            st["kural"] += 1
            self.ret[sebep[:40]] += 1
            if mark_seen:
                self.state.mark_seen(url)
            return False
        if self.state.is_sent(title, job.get("company", "")):
            st["gönderilmiş"] += 1
            return False
        text = f"{title}\n{job.get('description', '')}"
        job.update({"kova": kova, "years": F.required_years(text), "sozlesme": F.sozlesme(text),
                    "site": job.get("site") or kaynak})
        job.pop("_detay", None)
        with self.lock:
            self.adaylar[key] = job
        st["aday"] += 1
        return True

    # ------------------------------------------------------------------
    def panolar(self):
        from kaynaklar.panolar import topla

        panolar = [p for p in oku("is_panolari.json")["panolar"] if p["tur"] not in ("ats", "jobspy")]
        log(f"\n📋 1) İş panoları: {len(panolar)} kaynak")

        def tek(p):
            try:
                return p, topla(self.session(), p), ""
            except Exception as e:
                return p, [], type(e).__name__

        with ThreadPoolExecutor(6) as ex:
            for fut in as_completed([ex.submit(tek, p) for p in panolar]):
                p, jobs, err = fut.result()
                for j in jobs:
                    self.isle(j, p["ad"])
                st = self.stats[p["ad"]]
                log(f"   {'⚠️' if err else '✓'} {p['ad']:<22} {len(jobs):>5} ilan, {st['aday']:>3} aday {err}")

    def ats(self):
        from kaynaklar.ats import kesfet, listele

        sirketler = oku("sirketler.json")
        log(f"\n🏢 2) Şirket ilan altyapıları (ATS): {len(sirketler)} şirket")
        tekrar = (date.today() - timedelta(days=ATS_KESIF_TEKRAR_GUN)).isoformat()
        kesif = [s for s in sirketler
                 if s["sirket"] not in self.state.ats or
                 (not self.state.ats[s["sirket"]].get("ats") and self.state.ats[s["sirket"]].get("tarih", "") < tekrar)]
        kesif = kesif[:ATS_KESIF_LIMIT]
        if kesif:
            log(f"   🔎 {len(kesif)} şirketin ATS'si aranıyor…")
            with ThreadPoolExecutor(ATS_ESZAMANLI) as ex:
                futs = {ex.submit(kesfet, self.session(), s): s for s in kesif}
                for fut in as_completed(futs):
                    s = futs[fut]
                    try:
                        sonuc = fut.result()
                    except Exception:
                        sonuc = None
                    if sonuc is not None:  # ağ hatası değilse kaydet
                        self.state.ats[s["sirket"]] = {"ats": sonuc[0], "slug": sonuc[1],
                                                       "tarih": date.today().isoformat()}
            bulunan = sum(1 for s in kesif if self.state.ats.get(s["sirket"], {}).get("ats"))
            log(f"   🔎 keşif: {bulunan}/{len(kesif)} şirketin ATS'si bulundu")
        hedef = [(s, self.state.ats[s["sirket"]]) for s in sirketler
                 if self.state.ats.get(s["sirket"], {}).get("ats")]
        log(f"   📥 {len(hedef)} şirketin ilanları okunuyor…")

        def tek(s, a):
            try:
                return s, a, listele(self.session(), a["ats"], a["slug"], s["sirket"]), ""
            except Exception as e:
                return s, a, [], type(e).__name__

        hata = 0
        toplam = 0
        with ThreadPoolExecutor(ATS_ESZAMANLI) as ex:
            for fut in as_completed([ex.submit(tek, s, a) for s, a in hedef]):
                s, a, jobs, err = fut.result()
                hata += bool(err)
                toplam += len(jobs)
                for j in jobs:
                    j["site"] = f"{a['ats']}:{s['sirket']}"
                    self.isle(j, f"ATS-{a['ats']}")
        aday = sum(v["aday"] for k, v in self.stats.items() if k.startswith("ATS-"))
        log(f"   ✓ {toplam} ilan okundu, {aday} aday ({hata} şirkette hata)")

    def jobspy(self, butce_dk: float):
        from kaynaklar.jobspy_kaynak import ara

        sorgular = oku("arama_sorgulari.json")["sorgular"]
        start = self.state.meta.get("jobspy_cursor", 0) % max(len(sorgular), 1)
        sorgular = sorgular[start:] + sorgular[:start]
        son = time.monotonic() + butce_dk * 60
        log(f"\n🔍 3) LinkedIn/Indeed: {len(sorgular)} sorgu (bütçe {butce_dk:.0f} dk)")
        yapilan = 0
        for q in sorgular:
            if time.monotonic() > son:
                break
            for j in ara(q, JOBSPY_SAAT, JOBSPY_SONUC):
                self.isle(j, j.get("site", "jobspy"), mark_seen=True)
            yapilan += 1
        self.state.meta["jobspy_cursor"] = (start + yapilan) % max(len(sorgular), 1)
        log(f"   ✓ {yapilan} sorgu, {sum(self.stats[s]['aday'] for s in ('linkedin', 'indeed'))} aday")

    def tarayici(self, butce_dk: float):
        try:
            import tarayici as T
        except ImportError as e:
            log(f"\n🌐 4) Tarayıcı atlandı (patchright yok: {e})")
            return
        # ATS'si bulunamayan uzaktan şirketlerin kariyer sayfaları da taransın
        ekstra = [(s["sirket"], s["web"]) for s in oku("sirketler.json")
                  if s.get("web", "").startswith("http") and s.get("bolge") != "Varşova"
                  and not self.state.ats.get(s["sirket"], {}).get("ats") and s["sirket"] in self.state.ats]
        T.sirket_sayfasi_ekle("uzaktan_sirket_kariyer", ekstra)
        log(f"\n🌐 4) Gerçek Chrome ile tarama (bütçe {butce_dk:.0f} dk)")
        scraper = T.JobScraper(self.state, prefilter=F.title_prefilter, sites=self.args.sites,
                               deadline=time.monotonic() + butce_dk * 60)
        try:
            for job in scraper.iter_jobs():
                try:
                    self.isle(job, f"web-{job.get('site', '')}"[:30], seen_kontrol=False)  # tarayıcı zaten görülmüşleri atlar
                except Exception as e:
                    log(f"   ⚠️ ilan işlenemedi: {type(e).__name__}")
        except Exception as e:
            log(f"   ⚠️ tarayıcı durdu: {str(e).splitlines()[0][:150]}")
        if not PUBLIC_LOG:
            scraper.print_health_report()

    # ------------------------------------------------------------------
    def puanla_ve_gonder(self):
        from eslestirici import Eslestirici

        jobs = list(self.adaylar.values())
        log(f"\n🧠 Puanlama: {len(jobs)} aday ilan")
        if jobs:
            Eslestirici(ai=not self.args.no_ai).puanla(jobs)
        dump = open(self.args.dump, "w", encoding="utf-8") if self.args.dump else None
        for j in jobs:
            self.state.mark_seen(j["url"])
            if dump:
                dump.write(json.dumps({k: v for k, v in j.items() if k != "description"}, ensure_ascii=False) + "\n")
            if self.baraj_gecer(j):
                self.state.add_pending(j)
        if dump:
            dump.close()
        self.gonder()

    def baraj_gecer(self, j: dict) -> bool:
        """Puan barajı + AI okuması + güncel başlık kuralları. Kuyruktaki eski ilanlar da bununla süzülür
        (eski 50 barajıyla kuyruğa girmiş ilanlar gönderilmez)."""
        if j.get("puan", 0) < self.args.min_puan or F.title_prefilter(j.get("title", "")):
            return False
        if j.get("years") is not None and j["years"] >= F.MAX_YEARS_EXPERIENCE:
            return False
        ai = j.get("ai") or {}
        if ai.get("okuma") is None:  # yeniden sıralayıcı çalışmadıysa yalnızca puan
            return True
        return ai["okuma"] >= MIN_AI_OKUMA or (ai.get("anlamsal") or 0) >= MIN_AI_ANLAMSAL

    def gonder(self):
        bekleyen = sorted(self.state.pending.items(), key=lambda kv: -kv[1]["job"].get("puan", 0))
        bekleyen = [(k, v) for k, v in bekleyen if not self.state.is_sent(v["job"]["title"], v["job"].get("company", ""))]
        elenen = [k for k, v in bekleyen if not self.baraj_gecer(v["job"])]
        for k in elenen:
            self.state.pending.pop(k, None)
        bekleyen = [(k, v) for k, v in bekleyen if k not in elenen]
        secilen = bekleyen[: self.args.limit] if self.args.limit else bekleyen
        kova = Counter(v["job"].get("kova", "") for _, v in secilen)
        bugun = datetime.now().strftime("%d.%m.%Y")
        ozet = (f"🤖 <b>Remote İş Botu · {bugun}</b>\n"
                f"Bugün {len(secilen)} ilan" + (f" (kuyrukta {len(bekleyen) - len(secilen)} tane daha)" if len(bekleyen) > len(secilen) else "")
                + "\n" + "\n".join(f"• {k}: {n}" for k, n in kova.most_common()))
        if not secilen:
            ozet += "\nBugün barajı geçen yeni ilan yok."
        self.tg.send_text(ozet)
        gonderilen = 0
        for i, (key, v) in enumerate(secilen, 1):
            if self.tg.send_job(v["job"], i):
                self.state.mark_sent(v["job"])
                self.state.pending.pop(key, None)
                gonderilen += 1
            time.sleep(0.6)
        log(f"📨 {gonderilen}/{len(secilen)} ilan Telegram'a gönderildi.")

    def platform_hatirlat(self):
        son = self.state.meta.get("platform_tarih", "")
        if son and son >= (date.today() - timedelta(days=PLATFORM_HATIRLATMA_GUN)).isoformat():
            return
        import html

        satirlar = []
        for p in sorted(oku("ai_platformlari.json")["platformlar"], key=lambda p: -p.get("fit", 0))[:21]:
            satirlar.append(f"• <b>{html.escape(p['company'])}</b> — {html.escape(p['title'])}\n"
                            f"  {html.escape(p.get('location', ''))} · {html.escape(p.get('note', ''))}\n  {html.escape(p['url'])}")
        if self.tg.send_text("🧩 <b>AI eğitimi platformları (profil açıp başvurulur)</b>\n\n" + "\n".join(satirlar)):
            self.state.meta["platform_tarih"] = date.today().isoformat()

    def rapor(self):
        log("\n📊 KAYNAK RAPORU (ilan / aday)")
        for k, st in sorted(self.stats.items(), key=lambda kv: -kv[1]["aday"]):
            if st["ilan"]:
                log(f"   {k[:28]:<28} {st['ilan']:>6} / {st['aday']:>4}   "
                    + " ".join(f"{x}:{st[x]}" for x in ("konum", "kural", "başlık", "görülmüş", "eski") if st[x]))
        log("   En sık ret sebepleri: " + ", ".join(f"{k} ({n})" for k, n in self.ret.most_common(10)))

    # ------------------------------------------------------------------
    def calis(self):
        a = self.args
        log(f"🤖 Remote İş Botu başladı · bütçe {a.max_minutes:.0f} dk · ilk çalışma: {self.state.ilk_calisma}")
        if not a.send_only:
            adimlar = [("panolar", self.panolar, None), ("ats", self.ats, None)]
            for ad, fn, _ in adimlar:
                if ad in a.skip:
                    continue
                try:
                    fn()
                except Exception as e:
                    log(f"   ⚠️ {ad} adımı hata verdi: {type(e).__name__}: {str(e)[:120]}")
            ayrilan = 25  # AI puanlama + gönderim için
            if "jobspy" not in a.skip:
                try:
                    self.jobspy(min(a.jobspy_dk, max(0.0, self.kalan_dk() - ayrilan)))
                except Exception as e:
                    log(f"   ⚠️ jobspy adımı hata verdi: {type(e).__name__}")
            if "browser" not in a.skip and self.kalan_dk() - ayrilan > 5:
                self.tarayici(self.kalan_dk() - ayrilan)
            self.rapor()
            self.puanla_ve_gonder()
        else:
            self.gonder()
        self.platform_hatirlat()
        self.state.prune(KUYRUK_TTL_GUN)
        if not a.dry_run:
            self.state.save()
            log("💾 Hafıza kaydedildi.")
        log(f"⏱️ Toplam {(time.monotonic() - self.t0) / 60:.1f} dk")


def parse_args():
    p = argparse.ArgumentParser(description="Remote İş Botu")
    p.add_argument("--max-minutes", type=float, default=float(os.getenv("MAX_MINUTES", "300")))
    p.add_argument("--jobspy-dk", type=float, default=float(os.getenv("JOBSPY_DK", "60")),
                   help="LinkedIn/Indeed aramalarına en fazla kaç dakika")
    p.add_argument("--limit", type=int, default=GUNLUK_LIMIT, help="Bir çalışmada en fazla gönderilecek ilan (0=sınırsız)")
    p.add_argument("--min-puan", type=int, default=MIN_PUAN)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--send-only", action="store_true")
    p.add_argument("--no-ai", action="store_true", help="AI modellerini yükleme (sadece kural puanı)")
    p.add_argument("--no-browser", dest="skip", action="append_const", const="browser")
    p.add_argument("--no-jobspy", dest="skip", action="append_const", const="jobspy")
    p.add_argument("--no-ats", dest="skip", action="append_const", const="ats")
    p.add_argument("--no-boards", dest="skip", action="append_const", const="panolar")
    p.add_argument("--sites", nargs="*", help="Tarayıcıda sadece URL'sinde bu parça geçen linkler")
    p.add_argument("--dump", help="Puanlanan ilanları JSONL olarak yaz")
    a = p.parse_args()
    a.skip = a.skip or []
    return a


if __name__ == "__main__":
    Bot(parse_args()).calis()
