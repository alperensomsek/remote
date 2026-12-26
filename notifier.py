"""Telegram gönderimi (ALgpt notifier.py tarzı). Token yalnızca ortam değişkeninden (GitHub Secrets) okunur
ve asla loga yazılmaz. TELEGRAM_CHAT_ID verilmemişse bota yazdığın son mesajdan bulunur ve şifreli
hafızaya kaydedilir."""
from __future__ import annotations

import html
import time

import requests

from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

LIMIT = 4000


def _gizle(text: str) -> str:
    return text.replace(TELEGRAM_BOT_TOKEN, "***") if TELEGRAM_BOT_TOKEN else text


class Telegram:
    def __init__(self, state, dry_run: bool = False):
        self.state = state
        self.base = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
        self.chat_id = TELEGRAM_CHAT_ID or str(state.meta.get("chat_id", ""))
        self.dry_run = dry_run or not TELEGRAM_BOT_TOKEN
        if not TELEGRAM_BOT_TOKEN and not dry_run:
            print("⚠️ TELEGRAM_BOT_TOKEN yok → mesajlar sadece konsola yazılacak.")
        if not self.dry_run and not self.chat_id:
            self.chat_id = self._chat_bul()
            if self.chat_id:
                state.meta["chat_id"] = self.chat_id
                print("✅ Telegram sohbeti bulundu ve şifreli hafızaya kaydedildi.")
            else:
                print("⚠️ Telegram sohbeti bulunamadı: Telegram'da botuna /start yaz, sonra workflow'u tekrar çalıştır.")
                self.dry_run = True

    def _chat_bul(self) -> str:
        try:
            r = requests.get(f"{self.base}/getUpdates", timeout=30)
            for u in reversed(r.json().get("result", [])):
                chat = (u.get("message") or u.get("my_chat_member") or {}).get("chat") or {}
                if chat.get("type") == "private" and chat.get("id"):
                    return str(chat["id"])
        except Exception as e:
            print(f"   ⚠️ getUpdates hatası: {_gizle(type(e).__name__)}")
        return ""

    def _post(self, method: str, data: dict, attempts: int = 5) -> bool:
        from schedule_window import quiet_now

        if quiet_now():
            data = {**data, "disable_notification": "true"}
        for attempt in range(1, attempts + 1):
            try:
                res = requests.post(f"{self.base}/{method}", data=data, timeout=60)
                if res.status_code == 200:
                    return True
                if res.status_code == 429:
                    time.sleep(res.json().get("parameters", {}).get("retry_after", 5) + 1)
                    continue
                if res.status_code >= 500:
                    time.sleep(3 * attempt)
                    continue
                print(f"   ⚠️ Telegram hatası ({res.status_code}): {_gizle(res.text[:200])}")
                return False
            except requests.RequestException as e:
                print(f"   ⚠️ Telegram bağlantı hatası ({attempt}/{attempts}): {_gizle(type(e).__name__)}")
                time.sleep(3 * attempt)
        return False

    def send_text(self, text: str) -> bool:
        if self.dry_run:
            print("   [DRY-RUN] " + text.replace("\n", "\n             "))
            return True
        ok = True
        while text:
            part, text = text[:LIMIT], text[LIMIT:]
            ok &= self._post("sendMessage", {"chat_id": self.chat_id, "text": part, "parse_mode": "HTML",
                                             "disable_web_page_preview": "true"})
            time.sleep(0.4)
        return ok

    @staticmethod
    def ilan_mesaji(job: dict, sira: int | None = None) -> str:
        e = lambda v, n=200: html.escape(str(v or "")[:n])
        p = job.get("puan", 0)
        bant = "🟢 Çok uygun" if p >= 75 else "🟡 Uygun"  # 60 altı gönderilmez (config.MIN_PUAN)
        ai = job.get("ai") or {}
        ai_txt = ""
        if ai.get("okuma") is not None:
            ai_txt = f" · AI okuma %{int(ai['okuma'] * 100)}"
        etiket = [job.get("sozlesme"), job.get("salary")] + list(job.get("etiket") or [])
        etiket = " · ".join(e(x, 60) for x in etiket if x)
        eslesen = ", ".join(job.get("eslesen") or []) or "-"
        tarih = f" · 🗓 {e(job.get('date_posted'), 10)}" if job.get("date_posted") else ""
        bas = f"#{sira} " if sira else ""
        url = str(job.get("url") or "")[:700]
        return (f"{bas}📌 <b>{e(job.get('title'), 140)}</b>\n"
                f"🏢 {e(job.get('company'), 70)} · 📍 {e(job.get('location') or job.get('city'), 90)}{tarih}\n"
                f"🧭 {e(job.get('kova'), 40)} · {e(job.get('kategori'), 40)}\n"
                f"📊 <b>%{p}</b> {bant}{ai_txt}\n"
                + (f"🏷 {etiket}\n" if etiket else "")
                + f"✅ {e(eslesen, 160)}\n"
                f"🌐 {e(job.get('site'), 40)}\n🔗 {html.escape(url)}")

    def send_job(self, job: dict, sira: int | None = None) -> bool:
        return self.send_text(self.ilan_mesaji(job, sira))
