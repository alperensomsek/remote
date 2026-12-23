"""Şirketlerin ilan altyapıları (ATS) için resmi, herkese açık JSON uç noktaları.

Bot koruması yok, giriş istemez, hızlıdır. Bir şirketin hangi ATS'yi kullandığı bilinmiyorsa
kesfet() aday adlarla (ör. "scaleai", "scale-ai") sırayla dener; bulunan sonuç hafızaya yazılır.
"""
from __future__ import annotations

import html as html_lib
import re
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher

import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept": "application/json, text/xml;q=0.9, */*;q=0.8"}
TIMEOUT = 25
SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")


def _strip_html(raw: str, limit: int = 12000) -> str:
    raw = html_lib.unescape((raw or "")[:60000])
    text = re.sub(r"<(br|/p|/li|/h\d|/div)[^<>]*>", "\n", raw, flags=re.I)
    text = re.sub(r"<[^<>]+>", " ", text)
    text = html_lib.unescape(text)
    text = re.sub(r"[ \t\xa0]{2,}", " ", text)
    return re.sub(r"\n\s*\n+", "\n", text).strip()[:limit]


def _get(session: requests.Session, url: str, **kw):
    return session.get(url, headers=UA, timeout=TIMEOUT, **kw)


def _ad_benzer(a: str, b: str) -> bool:
    norm = lambda s: re.sub(r"[^a-z0-9]", "", re.sub(r"\(.*?\)|\b(inc|ltd|llc|gmbh|group|careers?|jobs?)\b", "",
                                                       (s or "").lower()))
    a, b = norm(a), norm(b)
    if not a or not b:
        return True
    return a in b or b in a or SequenceMatcher(None, a, b).ratio() >= 0.75


# ---------------------------------------------------------------------------
# Her ATS: liste(session, slug, sirket) -> [ilan]  |  kontrol(session, slug, sirket) -> bool
# ---------------------------------------------------------------------------
def greenhouse(s, slug, sirket):
    r = _get(s, f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        offices = ", ".join(o.get("name", "") for o in j.get("offices") or [] if o.get("name"))
        loc = (j.get("location") or {}).get("name", "")
        out.append({"title": j.get("title", ""), "company": sirket, "url": j.get("absolute_url", ""),
                    "location": " | ".join(x for x in (loc, offices) if x),
                    "description": _strip_html(j.get("content", "")),
                    "date_posted": (j.get("first_published") or j.get("updated_at") or "")[:10]})
    return out


def greenhouse_kontrol(s, slug, sirket):
    r = _get(s, f"https://boards-api.greenhouse.io/v1/boards/{slug}")
    return r.status_code == 200 and _ad_benzer(r.json().get("name", ""), sirket)


def _lever_get(s, slug, extra=""):
    """Lever'ın ABD ve AB sunucuları: önce ABD, 404 ise AB."""
    r = None
    for base in ("https://api.lever.co", "https://api.eu.lever.co"):
        try:
            r = _get(s, f"{base}/v0/postings/{slug}?mode=json{extra}")
        except requests.RequestException:
            continue
        if r.status_code == 200:
            return r
    if r is None:
        raise requests.ConnectionError("lever erişilemedi")
    return r


def lever(s, slug, sirket):
    r = _lever_get(s, slug)
    r.raise_for_status()
    out = []
    for j in r.json():
        cat = j.get("categories") or {}
        locs = cat.get("allLocations") or [cat.get("location", "")]
        desc = j.get("descriptionPlain") or ""
        for lst in j.get("lists") or []:
            desc += f"\n{lst.get('text', '')}\n{_strip_html(lst.get('content', ''))}"
        desc += "\n" + (j.get("additionalPlain") or "")
        ts = j.get("createdAt")
        out.append({"title": j.get("text", ""), "company": sirket, "url": j.get("hostedUrl", ""),
                    "location": " | ".join(x for x in locs if x),
                    "remote": (j.get("workplaceType") == "remote"), "description": desc[:12000],
                    "date_posted": _ms_tarih(ts)})
    return out


def lever_kontrol(s, slug, sirket):
    r = _lever_get(s, slug, "&limit=1")
    return r.status_code == 200 and isinstance(r.json(), list)


def ashby(s, slug, sirket):
    r = _get(s, f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true")
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        locs = [j.get("location", "")] + [x.get("location", "") for x in j.get("secondaryLocations") or []]
        addr = ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry", "")
        comp = (j.get("compensation") or {}).get("compensationTierSummary") or ""
        out.append({"title": j.get("title", ""), "company": sirket, "url": j.get("jobUrl", ""),
                    "location": " | ".join(x for x in locs + [addr] if x),
                    "remote": bool(j.get("isRemote")) or j.get("workplaceType") == "Remote",
                    "description": (j.get("descriptionPlain") or _strip_html(j.get("descriptionHtml", "")))[:12000],
                    "date_posted": (j.get("publishedAt") or "")[:10], "salary": comp})
    return out


def ashby_kontrol(s, slug, sirket):
    r = _get(s, f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
    return r.status_code == 200 and "jobs" in r.json()


def workable(s, slug, sirket):
    r = _get(s, f"https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true")
    r.raise_for_status()
    data = r.json()
    out = []
    for j in data.get("jobs", []):
        locs = [", ".join(x for x in (l.get("city"), l.get("region"), l.get("country")) if x)
                for l in j.get("locations") or []]
        if not locs:
            locs = [", ".join(x for x in (j.get("city"), j.get("state"), j.get("country")) if x)]
        out.append({"title": j.get("title", ""), "company": data.get("name") or sirket,
                    "url": j.get("url") or j.get("shortlink") or j.get("application_url", ""),
                    "location": " | ".join(x for x in locs if x), "remote": bool(j.get("telecommuting")),
                    "description": _strip_html(j.get("description", "")),
                    "date_posted": (j.get("published_on") or j.get("created_at") or "")[:10]})
    return out


def workable_kontrol(s, slug, sirket):
    r = _get(s, f"https://apply.workable.com/api/v1/widget/accounts/{slug}")
    return r.status_code == 200 and _ad_benzer(r.json().get("name", ""), sirket)


def smartrecruiters(s, slug, sirket, detay=None):
    out, offset = [], 0
    while offset < 1000:
        r = _get(s, f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset={offset}")
        r.raise_for_status()
        data = r.json()
        for j in data.get("content", []):
            loc = j.get("location") or {}
            out.append({"title": j.get("name", ""), "company": (j.get("company") or {}).get("name") or sirket,
                        "url": f"https://jobs.smartrecruiters.com/{slug}/{j.get('id')}",
                        "location": loc.get("fullLocation") or ", ".join(
                            x for x in (loc.get("city"), loc.get("country")) if x),
                        "remote": bool(loc.get("remote")), "description": "",
                        "date_posted": (j.get("releasedDate") or "")[:10],
                        "_detay": f"https://api.smartrecruiters.com/v1/companies/{slug}/postings/{j.get('id')}"})
        offset += 100
        if offset >= data.get("totalFound", 0):
            break
    return out


def smartrecruiters_detay(s, job):
    r = _get(s, job["_detay"])
    if r.status_code != 200:
        return ""
    secs = ((r.json().get("jobAd") or {}).get("sections") or {})
    return _strip_html("\n".join((v or {}).get("text", "") for v in secs.values()))


def smartrecruiters_kontrol(s, slug, sirket):
    r = _get(s, f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=1")
    if r.status_code != 200:
        return False
    data = r.json()
    if not data.get("totalFound"):
        return False
    name = ((data.get("content") or [{}])[0].get("company") or {}).get("name", "")
    return _ad_benzer(name, sirket)


def recruitee(s, slug, sirket):
    r = _get(s, f"https://{slug}.recruitee.com/api/offers/")
    r.raise_for_status()
    out = []
    for j in r.json().get("offers", []):
        out.append({"title": j.get("title", ""), "company": j.get("company_name") or sirket,
                    "url": j.get("careers_url", ""),
                    "location": j.get("location") or ", ".join(x for x in (j.get("city"), j.get("country")) if x),
                    "remote": bool(j.get("remote")),
                    "description": _strip_html(f"{j.get('description', '')}\n{j.get('requirements', '')}"),
                    "date_posted": (j.get("published_at") or "")[:10]})
    return out


def recruitee_kontrol(s, slug, sirket):
    r = _get(s, f"https://{slug}.recruitee.com/api/offers/")
    return r.status_code == 200 and "offers" in r.json()


def personio(s, slug, sirket):
    r = None
    for tld in ("de", "com"):
        r = _get(s, f"https://{slug}.jobs.personio.{tld}/xml?language=en")
        if r.status_code == 200 and r.text.lstrip().startswith("<"):
            break
    r.raise_for_status()
    root = ET.fromstring(r.content[:5_000_000])
    out = []
    for p in root.findall("position"):
        g = lambda t: (p.findtext(t) or "").strip()
        offices = [g("office")] + [o.text or "" for o in p.findall("additionalOffices/office")]
        desc = "\n".join(_strip_html(d.findtext("value") or "") for d in p.findall("jobDescriptions/jobDescription"))
        out.append({"title": g("name"), "company": sirket,
                    "url": f"https://{slug}.jobs.personio.de/job/{g('id')}",
                    "location": " | ".join(x for x in offices if x), "remote": "remote" in " ".join(offices).lower(),
                    "description": desc[:12000], "date_posted": g("createdAt")[:10]})
    return out


def personio_kontrol(s, slug, sirket):
    for tld in ("de", "com"):
        r = _get(s, f"https://{slug}.jobs.personio.{tld}/xml")
        if r.status_code == 200 and "<workzag-jobs" in r.text[:500]:
            return True
    return False


def breezy(s, slug, sirket):
    r = _get(s, f"https://{slug}.breezy.hr/json")
    r.raise_for_status()
    out = []
    for j in r.json():
        loc = j.get("location") or {}
        country = (loc.get("country") or {}).get("name", "") if isinstance(loc.get("country"), dict) else ""
        out.append({"title": j.get("name", ""), "company": (j.get("company") or {}).get("name") or sirket,
                    "url": j.get("url", ""), "location": ", ".join(x for x in (loc.get("name"), country) if x),
                    "remote": bool(loc.get("is_remote")), "description": "",
                    "date_posted": (j.get("published_date") or "")[:10]})
    return out


def breezy_kontrol(s, slug, sirket):
    r = _get(s, f"https://{slug}.breezy.hr/json")
    return r.status_code == 200 and isinstance(r.json(), list)


def _ms_tarih(ms) -> str:
    try:
        import datetime as dt

        return dt.datetime.utcfromtimestamp(int(ms) / 1000).date().isoformat()
    except Exception:
        return ""


ATS = {
    "greenhouse": (greenhouse, greenhouse_kontrol),
    "lever": (lever, lever_kontrol),
    "ashby": (ashby, ashby_kontrol),
    "workable": (workable, workable_kontrol),
    "smartrecruiters": (smartrecruiters, smartrecruiters_kontrol),
    "recruitee": (recruitee, recruitee_kontrol),
    "personio": (personio, personio_kontrol),
    "breezy": (breezy, breezy_kontrol),
}
KESIF_SIRASI = ["greenhouse", "lever", "ashby", "workable", "smartrecruiters", "recruitee", "personio", "breezy"]


def kesfet(session, sirket: dict):
    """Şirketin ATS'sini bulur: (ats, slug). Hiçbirinde yoksa ("", ""). Ağ hataları çoğunluktaysa None
    (sonuç hafızaya yazılmaz, sonraki çalışmada tekrar denenir)."""
    sluglar = [x for x in ([sirket.get("ats_slug")] if sirket.get("ats_slug") else []) + sirket.get("aday_sluglar", [])
               if x and SLUG_RE.match(x)]
    sluglar = list(dict.fromkeys(sluglar))[:3]
    sira = ([sirket["ats"]] if sirket.get("ats") in ATS else []) + [a for a in KESIF_SIRASI if a != sirket.get("ats")]
    ana = ("greenhouse", "lever", "ashby", "workable", "smartrecruiters")
    deneme = hata = 0
    for ats in sira:
        for slug in sluglar:
            deneme += ats in ana
            try:
                if ATS[ats][1](session, slug, sirket["sirket"]):
                    return ats, slug
            except requests.ConnectionError:
                # recruitee/personio/breezy alt alan adı yoksa DNS hatası normaldir
                hata += ats in ana
            except (requests.RequestException, ValueError, ET.ParseError):
                continue
    return None if deneme and hata * 2 >= deneme else ("", "")


def listele(session, ats: str, slug: str, sirket: str) -> list[dict]:
    if ats not in ATS or not SLUG_RE.match(slug or ""):
        return []
    return ATS[ats][0](session, slug, sirket)
