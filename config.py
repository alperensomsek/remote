"""Ayarlar. Gizli bilgiler (token vb.) ASLA burada değil: GitHub Secrets / yerelde .env dosyası."""
from __future__ import annotations

import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass


def _env_bool(name: str, default: bool) -> bool:
    v = os.getenv(name)
    return default if v is None else v.strip().lower() in {"1", "true", "yes", "evet", "on"}


KOK = os.path.dirname(os.path.abspath(__file__))
SITE_KLASORU = os.path.join(KOK, "taranacak_siteler")

# --- Telegram (GitHub Secrets) ---------------------------------------------------------------
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()  # boşsa bota yazdığın ilk mesajdan bulunur

# --- Eleme / puan -----------------------------------------------------------------------------
MIN_PUAN = int(os.getenv("MIN_PUAN", "60"))          # Telegram'a gitmesi için gereken puan (0-100); 26.12.2026: 50 çok gevşekti
# AI'ın ilanı CV ile yan yana okuyup verdiği uyum (0-1). Kural puanı tek başına baraja taşıyamasın diye ayrıca istenir;
# anlamsal benzerlik çok yüksekse (≥ MIN_AI_ANLAMSAL) okuması biraz düşük ilan da geçer.
MIN_AI_OKUMA = float(os.getenv("MIN_AI_OKUMA", "0.40"))
MIN_AI_ANLAMSAL = 0.70
MAX_YEARS_EXPERIENCE = 5                              # Bu kadar ya da daha fazla yıl tecrübe isteyen ilan elenir (5+ = ret)
SADECE_B2B_ELE = _env_bool("SADECE_B2B_ELE", True)    # Varşova ilanı yalnızca B2B veriyorsa ele (UoP/zlecenie iste)
BLACK_LIST_COMPANIES: list[str] = []                  # Bu şirketlerin ilanları gönderilmez

# --- Gönderim ---------------------------------------------------------------------------------
GUNLUK_LIMIT = int(os.getenv("GUNLUK_LIMIT", "30"))   # Bir çalışmada en fazla kaç ilan (en yüksek puanlılar; kalan kuyrukta bekler)
KUYRUK_TTL_GUN = 10
PLATFORM_HATIRLATMA_GUN = 30                          # AI platformları listesini kaç günde bir hatırlat

# --- Kaynaklar --------------------------------------------------------------------------------
JOBSPY_SAAT = int(os.getenv("JOBSPY_SAAT", "72"))       # LinkedIn/Indeed: son kaç saatin ilanları
JOBSPY_SONUC = int(os.getenv("JOBSPY_SONUC", "40"))      # sorgu başına sonuç
ATS_ESZAMANLI = int(os.getenv("ATS_ESZAMANLI", "12"))   # aynı anda kaç şirket API isteği
ATS_KESIF_LIMIT = int(os.getenv("ATS_KESIF_LIMIT", "300"))  # bir çalışmada ATS'si aranacak yeni şirket sayısı
ATS_KESIF_TEKRAR_GUN = 45                              # ATS'si bulunamayan şirket kaç gün sonra tekrar denenir
ILAN_MAX_YAS_GUN = int(os.getenv("ILAN_MAX_YAS_GUN", "45"))  # tarihli ilanlarda bundan eskisi atlanır

# --- Tarayıcı (ALgpt'den: gerçek Chrome + patchright, çerez onayı, Cloudflare bekleme) ------
BROWSER_CHANNEL = os.getenv("BROWSER_CHANNEL", "chrome")
HEADLESS = _env_bool("HEADLESS", False)                    # True yaparsan Cloudflare'li siteler engellenir
BROWSER_WINDOW = os.getenv("BROWSER_WINDOW", "offscreen")
BROWSER_PROFILE_DIR = os.getenv("BROWSER_PROFILE_DIR", os.path.join(KOK, ".browser-profile"))
REQUEST_DELAY = (1.0, 2.2)
MAX_JOBS_PER_SITE = 0
MAX_PAGES = int(os.getenv("MAX_PAGES", "10"))          # ALgpt ile aynı: aramada en fazla 10 sonuç sayfası
LINKEDIN_MAX_PAGES = 25                                 # LinkedIn sayfası 10 ilan: 25 sayfa = 250 ilan
COMPANY_MAX_PAGES = int(os.getenv("COMPANY_MAX_PAGES", "3"))
STOP_AFTER_SEEN_PAGES = 2
DISABLED_SITES: list[str] = []

# --- Hafıza -----------------------------------------------------------------------------------
SEEN_TTL_DAYS = 45
SENT_TTL_DAYS = 180

# GitHub Actions logları public: ilan başlığı/şirket loga yazılmaz.
PUBLIC_LOG = os.getenv("GITHUB_ACTIONS") == "true" and not _env_bool("VERBOSE_LOG", False)
