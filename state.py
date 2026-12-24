"""Kalıcı hafıza: hangi ilanlar tarandı, hangileri Telegram'a gönderildi.

Tek dosya: state.json (STATE_KEY varsa şifreli state.json.enc)
{
  "version": 2,
  "seen": {"<kanonik-url>": "2026-11-14", ...},       # taranan ilanlar (TTL ile silinir)
  "sent": {"<parmak-izi>": {"title":..,"company":..,"url":..,"date":..}, ...}
}

Neden böyle?
- Siteler aynı ilanın URL'sine her gün farklı takip parametreleri ekliyor
  (?refId=, ?trackingId=, utm_...). canonical_url() bunları atıp ilanın gerçek
  kimliğini çıkarır (LinkedIn ilan no, Indeed jk=, Talent id= ...).
- Aynı ilan farklı URL ile tekrar yayınlanabiliyor. Bu yüzden Telegram'a
  gönderilenler ayrıca "normalize başlık + şirket" parmak iziyle tutulur.
- Kayıtlar tarih taşır ve TTL dolunca silinir; dosya şişmez.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import date, timedelta
from urllib.parse import parse_qs, urlsplit

import cross_dedup

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

STATE_FILE = "state.json"
# STATE_KEY tanımlıysa hafıza şifreli tutulur (public repo'da başvuru geçmişin okunamasın).
STATE_KEY = os.getenv("STATE_KEY", "").strip()

UNKNOWN_COMPANIES = {"", "see link", "see job link", "seelink", "unknown", "unknown company", "n/a"}

# ---------------------------------------------------------------------------
# URL kanonikleştirme
# ---------------------------------------------------------------------------
# Bu sitelerde ilan kimliği query string içinde durur; query'yi atarsak
# bütün ilanlar aynı URL'ye düşer. Diğer sitelerde query tamamen atılır.
_ID_PARAMS = {
    "indeed.": ("jk", "vjk"),
    "talent.com": ("id",),
    "glassdoor.": ("jobListingId", "jl"),
}


def canonical_url(url: str) -> str:
    if not url:
        return ""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return url.strip()
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = re.sub(r"/{2,}", "/", parts.path).rstrip("/")
    query = parse_qs(parts.query)

    # LinkedIn: /jobs/view/4385500765 veya /jobs/view/python-dev-at-x-4385500765
    if "linkedin.com" in host:
        m = re.search(r"/jobs/view/(?:[^/]*?-)?(\d{6,})", path)
        if m:
            return f"linkedin.com/jobs/view/{m.group(1)}"
        if "currentJobId" in query:
            return f"linkedin.com/jobs/view/{query['currentJobId'][0]}"

    # Europelanguagejobs: ilanların linki yok; kimlik URL fragment'ında (#ilan-basligi)
    if "europelanguagejobs" in host and parts.fragment:
        return f"{host}{path}#{parts.fragment}"

    # CareersInPoland: /job/539540,title-warszawa ve /job/539540,title aynı ilan
    m = re.match(r"/job/(\d+)", path)
    if m and "careersinpoland" in host:
        return f"{host}/job/{m.group(1)}"

    for host_key, params in _ID_PARAMS.items():
        if host_key in host:
            for p in params:
                if p in query and query[p][0]:
                    return f"{host}/job?{p}={query[p][0]}".replace("vjk=", "jk=").replace("jl=", "jobListingId=")

    return f"{host}{path}"


# ---------------------------------------------------------------------------
# Başlık / şirket parmak izi
# ---------------------------------------------------------------------------
_TITLE_NOISE = re.compile(
    r"\((?:[mkfwdx]\s*/\s*)+[mkfwdx]\)|\b(?:m|k|f|w)/(?:m|k|f|w)(?:/(?:d|x))?\b"
    r"|\b(?:hybrid|remote|on-?site|full[- ]time|part[- ]time|b2b|uop|warsaw|warszawa|poland|polska)\b",
    re.IGNORECASE,
)


def normalize_title(title: str) -> str:
    t = _TITLE_NOISE.sub(" ", (title or "").lower())
    t = re.sub(r"[^a-z0-9ąćęłńóśźżçğıöşü]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def normalize_company(company: str) -> str:
    c = (company or "").strip().lower()
    if c in UNKNOWN_COMPANIES:
        return ""
    c = re.sub(r"\b(sp\.?\s*z\s*o\.?\s*o\.?|s\.?a\.?|ltd\.?|llc|inc\.?|gmbh|group|poland|polska)\b", " ", c)
    c = re.sub(r"[^a-z0-9ąćęłńóśźżçğıöşü]+", " ", c)
    return re.sub(r"\s+", " ", c).strip()


def fingerprint(title: str, company: str) -> str:
    return f"{normalize_title(title)}|{normalize_company(company)}"


# ---------------------------------------------------------------------------
# Hafıza
# ---------------------------------------------------------------------------
class JobState:
    """seen: taranan URL'ler | sent: gönderilenler | pending: kuyruk | ats: şirket→ATS keşif sonucu |
    cursor: tarayıcının kaldığı link | meta: chat_id, platform hatırlatma tarihi vb."""

    def __init__(self, path: str = STATE_FILE, seen_ttl_days: int = 45, sent_ttl_days: int = 180):
        self.path = path
        self.seen_ttl = seen_ttl_days
        self.sent_ttl = sent_ttl_days
        self.today = date.today().isoformat()
        self.seen: dict[str, str] = {}
        self.sent: dict[str, dict] = {}
        self.pending: dict[str, dict] = {}
        self.ats: dict[str, dict] = {}
        self.cursor: int = 0
        self.meta: dict = {}
        self._load()
        self._rebuild_title_index()

    @property
    def enc_path(self) -> str:
        return self.path + ".enc"

    def _load(self):
        data = None
        try:
            if STATE_KEY and os.path.exists(self.enc_path):
                from cryptography.fernet import Fernet

                with open(self.enc_path, "rb") as f:
                    data = json.loads(Fernet(STATE_KEY.encode()).decrypt(f.read()).decode("utf-8"))
            elif os.path.exists(self.path):
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
        except Exception as e:
            print(f"⚠️ Hafıza okunamadı ({type(e).__name__}); boş hafızayla başlanıyor.")
        if data:
            self.seen = dict(data.get("seen", {}))
            self.sent = dict(data.get("sent", {}))
            self.pending = dict(data.get("pending", {}))
            self.ats = dict(data.get("ats", {}))
            self.cursor = int(data.get("cursor", 0))
            self.meta = dict(data.get("meta", {}))

    @property
    def ilk_calisma(self) -> bool:
        return not self.seen and not self.sent

    def _rebuild_title_index(self):
        self._sent_titles = {fp.split("|", 1)[0] for fp in self.sent}

    def is_seen(self, url: str) -> bool:
        return canonical_url(url) in self.seen

    def mark_seen(self, url: str):
        key = canonical_url(url)
        if key:
            self.seen[key] = self.today

    def is_sent(self, title: str, company: str) -> bool:
        if cross_dedup.sent_by_other_bot(title, company):  # Polonya/Türkiye/Remote botundan biri göndermiş
            return True
        fp = fingerprint(title, company)
        if fp in self.sent:
            return True
        norm_title = fp.split("|", 1)[0]
        return len(norm_title) >= 8 and not normalize_company(company) and norm_title in self._sent_titles

    def mark_sent(self, job: dict):
        fp = fingerprint(job.get("title", ""), job.get("company", ""))
        self.sent[fp] = {"title": job.get("title", ""), "company": job.get("company", ""), "url": job.get("url", ""),
                         "date": self.today}
        self._sent_titles.add(fp.split("|", 1)[0])
        self.mark_seen(job.get("url", ""))

    def add_pending(self, job: dict):
        key = fingerprint(job.get("title", ""), job.get("company", ""))
        old = self.pending.get(key)
        if old is None or job.get("puan", 0) > old["job"].get("puan", 0):
            keep = {k: v for k, v in job.items() if k not in ("description", "card")}
            self.pending[key] = {"job": keep, "date": self.today}

    def prune(self, pending_ttl_days: int = 10):
        cut = lambda days: (date.today() - timedelta(days=days)).isoformat()
        self.pending = {k: v for k, v in self.pending.items() if v.get("date", self.today) >= cut(pending_ttl_days)}
        self.seen = {k: d for k, d in self.seen.items() if d >= cut(self.seen_ttl)}
        self.sent = {k: v for k, v in self.sent.items() if v.get("date", self.today) >= cut(self.sent_ttl)}
        self._rebuild_title_index()

    def save(self):
        try:  # diğer botlar okusun diye gönderilenlerin imzalı özeti (ilan adı içermez)
            cross_dedup.write_hashes(self.sent)
        except Exception as e:
            print(f"⚠️ sent_hashes.txt yazılamadı ({type(e).__name__})")
        data = {"version": 1, "cursor": self.cursor, "seen": self.seen, "sent": self.sent, "pending": self.pending,
                "ats": self.ats, "meta": self.meta}
        raw = json.dumps(data, ensure_ascii=False, indent=0, sort_keys=True).encode("utf-8")
        target = self.path
        if STATE_KEY:
            from cryptography.fernet import Fernet

            raw, target = Fernet(STATE_KEY.encode()).encrypt(raw), self.enc_path
        directory = os.path.dirname(os.path.abspath(self.path))
        fd, tmp = tempfile.mkstemp(dir=directory, prefix=".state-", suffix=".json")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(raw)
            os.replace(tmp, target)
            if STATE_KEY and os.path.exists(self.path):
                os.remove(self.path)
        except Exception:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
