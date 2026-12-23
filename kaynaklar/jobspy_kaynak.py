"""LinkedIn ve Indeed aramaları (python-jobspy; LinkedIn'in giriş istemeyen 'guest' uç noktası).

Sorgular: taranacak_siteler/arama_sorgulari.json (Aralık 2026 taramasında kullanılanlar + AI eğitimi).
"""
from __future__ import annotations

import random
import time


def _str(v) -> str:
    if v is None:
        return ""
    try:
        import math

        if isinstance(v, float) and math.isnan(v):
            return ""
    except Exception:
        pass
    return str(v)


def ara(sorgu: dict, saat: int, sonuc: int) -> list[dict]:
    from jobspy import scrape_jobs

    out = []
    for site in sorgu.get("siteler", ["linkedin"]):
        kw = dict(site_name=[site], search_term=sorgu["terim"], location=sorgu["konum"], results_wanted=sonuc,
                  hours_old=saat, verbose=0, description_format="markdown")
        if site == "linkedin":
            kw["linkedin_fetch_description"] = True
            if sorgu.get("uzaktan"):
                kw["is_remote"] = True
        if site == "indeed":
            if not sorgu.get("indeed_ulke"):
                continue
            kw["country_indeed"] = sorgu["indeed_ulke"]
            kw["location"] = sorgu["konum"] if "," in sorgu["konum"] else ""
            if sorgu.get("uzaktan"):
                kw["is_remote"] = True
        try:
            df = scrape_jobs(**kw)
        except Exception as e:
            print(f"      ⚠️ [{site}] '{sorgu['terim']}' aranamadı: {type(e).__name__}")
            time.sleep(5)
            continue
        for _, r in df.iterrows():
            loc = _str(r.get("location"))
            remote = bool(r.get("is_remote")) if _str(r.get("is_remote")) else False
            # LinkedIn'de "remote" filtresiyle aranan ilanlar uzaktan sayılır (konum alanında sadece "Poland" yazar)
            remote = remote or (site == "linkedin" and bool(sorgu.get("uzaktan")))
            sal = ""
            if _str(r.get("min_amount")):
                sal = f"{_str(r.get('min_amount'))}-{_str(r.get('max_amount'))} {_str(r.get('currency'))}/{_str(r.get('interval'))}"
            out.append({"title": _str(r.get("title")), "company": _str(r.get("company")),
                        "url": _str(r.get("job_url")), "location": f"Remote - {loc}" if remote else loc,
                        "remote": remote, "description": _str(r.get("description"))[:12000],
                        "date_posted": _str(r.get("date_posted"))[:10], "salary": sal, "site": site,
                        "card_only": not _str(r.get("description"))})
        time.sleep(random.uniform(8, 15))  # LinkedIn hızlı isteklerde 429 veriyor
    return out
