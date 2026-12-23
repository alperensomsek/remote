"""Uzaktan iş panoları: resmi API / RSS uç noktaları (taranacak_siteler/is_panolari.json)."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

import requests

from kaynaklar.ats import UA, _strip_html

TIMEOUT = 40


def _j(s, url, **kw):
    r = s.get(url, headers=UA, timeout=TIMEOUT, **kw)
    r.raise_for_status()
    return r.json()


def remotive(s, pano):
    out = []
    for cat in ("", "customer-support", "data", "qa", "all-others", "finance-legal", "hr", "writing"):
        url = pano["url"] + (f"?category={cat}" if cat else "?limit=300")
        for j in _j(s, url).get("jobs", []):
            out.append({"title": j.get("title", ""), "company": j.get("company_name", ""), "url": j.get("url", ""),
                        "location": "Remote | " + (j.get("candidate_required_location") or ""), "remote": True,
                        "description": _strip_html(j.get("description", "")), "date_posted": (j.get("publication_date") or "")[:10],
                        "salary": j.get("salary", "")})
    return out


def remoteok(s, pano):
    out = []
    for j in _j(s, pano["url"])[1:]:
        out.append({"title": j.get("position", ""), "company": j.get("company", ""), "url": j.get("url", ""),
                    "location": "Remote | " + (j.get("location") or ""), "remote": True,
                    "description": _strip_html(j.get("description", "")), "date_posted": (j.get("date") or "")[:10],
                    "salary": f"${j['salary_min']}-{j['salary_max']}" if j.get("salary_min") else ""})
    return out


def himalayas(s, pano):
    out = []
    offset = 0
    while offset < 1500:
        data = _j(s, f"{pano['url']}?limit=20&offset={offset}")
        jobs = data.get("jobs", [])
        offset += len(jobs)
        for j in jobs:
            restr = j.get("locationRestrictions") or []
            out.append({"title": j.get("title", ""), "company": j.get("companyName", ""),
                        "url": j.get("applicationLink") or j.get("guid", ""),
                        "location": "Remote | " + (", ".join(restr) if restr else "Worldwide"), "remote": True,
                        "description": _strip_html(j.get("description", "")),
                        "date_posted": _tarih(j.get("pubDate"))})
        if not jobs:
            break
    return out


def jobicy(s, pano):
    out = []
    for geo in ("europe", "poland", "turkey", "anywhere", "emea"):
        try:
            data = _j(s, f"{pano['url']}?count=100&geo={geo}")
        except requests.HTTPError:
            continue
        for j in data.get("jobs", []):
            out.append({"title": j.get("jobTitle", ""), "company": j.get("companyName", ""), "url": j.get("url", ""),
                        "location": "Remote | " + (j.get("jobGeo") or geo), "remote": True,
                        "description": _strip_html(j.get("jobDescription", "")),
                        "date_posted": (j.get("pubDate") or "")[:10]})
    return out


def workingnomads(s, pano):
    out = []
    for j in _j(s, pano["url"]):
        out.append({"title": j.get("title", ""), "company": j.get("company_name", ""), "url": j.get("url", ""),
                    "location": "Remote | " + (j.get("location") or ""), "remote": True,
                    "description": _strip_html(j.get("description", "")), "date_posted": (j.get("pub_date") or "")[:10]})
    return out


def arbeitnow(s, pano):
    out = []
    url = pano["url"]
    for _ in range(5):
        data = _j(s, url)
        for j in data.get("data", []):
            out.append({"title": j.get("title", ""), "company": j.get("company_name", ""), "url": j.get("url", ""),
                        "location": ("Remote | " if j.get("remote") else "") + (j.get("location") or ""),
                        "remote": bool(j.get("remote")), "description": _strip_html(j.get("description", "")),
                        "date_posted": ""})
        url = (data.get("links") or {}).get("next")
        if not url:
            break
    return out


def rss(s, pano):
    r = s.get(pano["url"], headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    root = ET.fromstring(r.content[:8_000_000])
    out = []
    for it in root.iter("item"):
        g = lambda t: (it.findtext(t) or "").strip()
        title = g("title")
        company = ""
        m = re.match(r"^(.{2,60}?):\s+(.+)$", title)  # WWR: "Şirket: Başlık"
        if m and "weworkremotely" in pano["url"]:
            company, title = m.group(1), m.group(2)
        region = g("region") or ""
        out.append({"title": title, "company": company or g("{http://purl.org/dc/elements/1.1/}creator"),
                    "url": g("link"), "location": "Remote | " + region, "remote": True, "remote_board": True,
                    "description": _strip_html(g("description") or g("{http://purl.org/rss/1.0/modules/content/}encoded")),
                    "date_posted": ""})
    return out


def _tarih(v) -> str:
    """Unix zaman damgası ya da ISO metin -> YYYY-MM-DD."""
    if v in (None, ""):
        return ""
    try:
        import datetime as dt

        x = float(v)
        if x > 1e11:  # milisaniye
            x /= 1000
        return dt.datetime.fromtimestamp(x, dt.timezone.utc).date().isoformat()
    except (TypeError, ValueError):
        return str(v)[:10]


TURLER = {"remotive": remotive, "remoteok": remoteok, "himalayas": himalayas, "jobicy": jobicy,
          "workingnomads": workingnomads, "arbeitnow": arbeitnow, "rss": rss}


def topla(session, pano: dict) -> list[dict]:
    fn = TURLER.get(pano["tur"])
    if not fn:
        return []
    jobs = fn(session, pano)
    for j in jobs:
        j["site"] = pano["ad"]
    return jobs
