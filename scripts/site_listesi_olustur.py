"""taranacak_siteler/ klasöründeki listeleri yeniden üretir (tek seferlik / bakım aracı).

Kaynaklar:
  * remoteintech/remote-jobs, yanirs/established-remote, lukasz-madon/awesome-remote-job (GitHub, açık listeler)
    -> Avrupa / dünya geneli uzaktan çalışan şirketler
  * _secilmis_sirketler.json -> elle seçilmiş AI eğitimi, Türkiye, Polonya, BPO şirketleri
  * ALgpt (alperensomsek/alperen) -> Polonya iş siteleri arama linkleri ve Varşova şirket kariyer sayfaları
  * önceki tarama (Aralık 2026, 285 ilan) -> ilan veren şirketler

Kullanım:
  python scripts/site_listesi_olustur.py --ham taranacak_siteler/_liste_ham.json \
      --algpt ../alperen --onceki ../is-ilanlari/data.json
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
from urllib.parse import urlsplit

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "taranacak_siteler")


def anahtar(ad: str) -> str:
    ad = re.sub(r"\(.*?\)|\b(careers?|inc|ltd|llc|gmbh|sp\.? ?z ?o\.?o\.?|s\.a\.|group|plc)\b", " ", ad.lower())
    return re.sub(r"[^a-z0-9]+", "", ad)


def aday_sluglar(ad: str, web: str, bilinen: str = "") -> list[str]:
    out = []
    host = ""
    try:
        host = (urlsplit(web if "://" in web else "http://" + web).hostname or "").lower()
    except ValueError:
        pass
    host = re.sub(r"^(www|careers?|jobs|about|work|kariyer|kariera)\.", "", host)
    for c in (bilinen, anahtar(ad), re.sub(r"[^a-z0-9]+", "-", re.sub(r"\(.*?\)", "", ad.lower())).strip("-"),
              host.split(".")[0] if host else ""):
        if c and c not in out and len(c) >= 2:
            out.append(c)
    return out[:3]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ham", required=True)
    ap.add_argument("--algpt", required=True)
    ap.add_argument("--onceki")
    a = ap.parse_args()

    sirketler: dict[str, dict] = {}

    def ekle(ad, web, bolge, kaynak, ats="", slug=""):
        k = anahtar(ad)
        if not k:
            return
        if k in sirketler:
            s = sirketler[k]
            if kaynak not in s["kaynak"]:
                s["kaynak"] += f", {kaynak}"
            if ats and not s["ats"]:
                s["ats"], s["ats_slug"] = ats, slug
            return
        sirketler[k] = {"sirket": ad.strip(), "web": web, "bolge": bolge, "kaynak": kaynak, "ats": ats,
                        "ats_slug": slug, "aday_sluglar": aday_sluglar(ad, web, slug)}

    for s in json.load(open(os.path.join(KOK, "_secilmis_sirketler.json"), encoding="utf-8")):
        ekle(s["sirket"], s["web"], s["bolge"], "elle seçildi", s.get("ats", ""), s.get("ats_slug", ""))
    for s in json.load(open(a.ham, encoding="utf-8")):
        ekle(s["sirket"], s["web"], s["bolge"], s["kaynak"], s.get("ats", ""), s.get("ats_slug", ""))

    # ALgpt: Varşova şirket kariyer sayfaları
    ns: dict = {}
    exec(open(os.path.join(a.algpt, "company_sites.py"), encoding="utf-8").read(), ns)
    for ad, url in ns["COMPANY_CAREER_SITES"]:
        ekle(ad, url, "Varşova", "ALgpt kariyer sayfası")
    if a.onceki and os.path.exists(a.onceki):
        for r in json.load(open(a.onceki, encoding="utf-8")):
            if r["b"] != "Platform" and r["c"]:
                ekle(r["c"], "", "Varşova" if r["b"] == "Varşova" else "uzaktan", "önceki tarama (Ara 2026)")

    liste = sorted(sirketler.values(), key=lambda s: (s["kaynak"] != "elle seçildi", s["sirket"].lower()))
    json.dump(liste, open(os.path.join(KOK, "sirketler.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(liste), "şirket")

    # ALgpt: tarayıcı ile taranan arama linkleri + şirket kariyer sayfaları
    src = open(os.path.join(a.algpt, "scraper.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    links = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "ALL_JOB_LINKS":
            links = ast.literal_eval(node.value)
    klasorler = {f"pl_{k}": v for k, v in links.items()}
    klasorler["varsova_sirket_kariyer"] = [u for _, u in ns["COMPANY_CAREER_SITES"]]
    json.dump({"aciklama": "Gerçek Chrome ile (ALgpt tarayıcı katmanı) sırayla taranan linkler. "
                           "Süre dolarsa kaldığı yerden devam eder.",
               "sirket_adlari": {u: ad for ad, u in ns["COMPANY_CAREER_SITES"]},
               "klasorler": klasorler},
              open(os.path.join(KOK, "tarayici_linkleri.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(sum(len(v) for v in klasorler.values()), "tarayıcı linki")


if __name__ == "__main__":
    main()
