import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import filtreler as F  # noqa: E402

EN = ("We are looking for an analyst to join our team. You will work with data and the team on reports. "
      "This is a great role for you and we offer a lot to the right person in our company. ") * 3


def kova(**job):
    job.setdefault("description", EN)
    return F.konum_karari(job)


def test_remote_poland_ok():
    assert kova(title="Data Analyst", location="Remote - Poland")[0] == F.U_PLTR


def test_remote_turkey_ok():
    assert kova(title="AI Trainer", location="Istanbul, Turkey", remote=True)[0] == F.U_PLTR


def test_remote_emea_ok():
    assert kova(title="Support", location="Remote, EMEA")[0] == F.U_AVR


def test_remote_us_only_rejected():
    k, sebep = kova(title="Support", location="Remote - United States")
    assert not k and "united states" in sebep.lower()


def test_remote_US_abbrev_rejected():
    assert not kova(title="Analyst", location="Remote (US)")[0]


def test_multi_location_any_ok():
    assert kova(title="Analyst", location="Remote - US | Remote - Poland")[0] == F.U_PLTR


def test_join_us_is_not_usa():
    assert kova(title="Analyst", location="Remote", description="Join us! " + EN)[0] == F.U_BELIRSIZ


def test_remote_with_us_restriction_in_description():
    d = EN + " Candidates must be located in the United States and authorized to work in the US."
    assert not kova(title="AI Trainer", location="Remote", description=d)[0]


def test_restriction_ignored_when_poland_listed():
    d = EN + " You must be based in one of: Poland, Germany, Spain or Turkey."
    assert kova(title="AI Trainer", location="Remote", description=d)[0]


def test_warsaw_office_ok():
    assert kova(title="KYC Analyst", location="Warsaw, Masovian, Poland")[0] == F.VARSOVA


def test_krakow_office_rejected():
    assert not kova(title="KYC Analyst", location="Kraków, Poland")[0]


def test_turkey_office_rejected():
    k, sebep = kova(title="Analyst", location="Istanbul, Türkiye")
    assert not k and "Türkiye" in sebep


def test_london_office_rejected():
    assert not kova(title="Analyst", location="London, United Kingdom")[0]


def test_title_rules():
    assert F.title_prefilter("Senior Data Analyst")
    assert F.title_prefilter("Compliance Manager")
    assert F.title_prefilter("Data Analyst Intern")
    assert F.title_prefilter("German Speaking Customer Support")
    assert not F.title_prefilter("AI Trainer - Mathematics Expert")
    assert not F.title_prefilter("Turkish Speaking Customer Support")


def test_polish_requirement_rejected():
    job = {"title": "KYC Analyst", "description": EN + " Fluent Polish and English are required."}
    assert F.hard_reject(job, F.VARSOVA) == "Lehçe şartı"


def test_polish_plus_ok():
    job = {"title": "KYC Analyst", "description": EN + " Polish language is a plus."}
    assert F.hard_reject(job, F.VARSOVA) == ""


def test_polish_posting_rejected():
    pl = ("Szukamy osoby do pracy w dziale analiz. Będziesz odpowiedzialny za raporty i współpracę z zespołem, "
          "który jest w Warszawie oraz dla klientów. Oferujemy umowę o pracę i pracę w miłym zespole, że "
          "nie będziesz się nudzić. ") * 3
    assert F.hard_reject({"title": "Analityk", "description": pl}, F.VARSOVA) == "ilan Lehçe yazılmış"


def test_years_rejected():
    job = {"title": "Risk Analyst", "description": EN + " At least 7 years of experience in banking."}
    assert "yıl" in F.hard_reject(job, F.VARSOVA)


def test_b2b_only_warsaw_rejected_but_remote_ok():
    job = {"title": "Data Analyst", "description": EN + " Contract: B2B only."}
    assert F.hard_reject(job, F.VARSOVA) == "yalnızca B2B (UoP/zlecenie yok)"
    assert F.hard_reject(job, F.U_AVR) == ""


def test_contract_detection():
    assert F.sozlesme("umowa o pracę lub B2B") == "UoP/B2B"
    assert F.sozlesme("umowa zlecenie") == "Zlecenie"
    assert F.sozlesme("This is a freelance, hourly contract role") == "Freelance"


def test_citizenship_rejected():
    job = {"title": "Analyst", "description": EN + " EU citizenship required."}
    assert F.hard_reject(job, F.U_AVR).startswith("uygunluk")


def test_card_helpers():
    assert F.card_wrong_city("Data Analyst\nACME\nKraków")
    assert not F.card_wrong_city("Data Analyst\nACME\nWarszawa")
    assert F.card_abroad("Analyst\nNew York, NY, US")
    assert not F.card_abroad("Analyst\nRemote, Europe")


def test_bare_remote_with_foreign_country_list_rejected():
    assert not kova(title="STEM Fellow", location="Canada; United Kingdom; United States | Remote")[0]
    assert not kova(title="Analyst", location="New York City, NY (Hybrid) | Remote")[0]


def test_staff_title_rejected():
    assert F.title_prefilter("Staff Technical Writer")


def test_more_countries_rejected():
    assert not kova(title="Specialist", location="Remote | Lebanon")[0]
    assert not kova(title="Developer", location="Remote | United Arab Emirates")[0]
    assert not kova(title="Account Executive", location="Remote | U.S.")[0]
    assert kova(title="Support", location="Remote | Worldwide")[0] == F.U_AVR


def test_us_states_rejected():
    assert not kova(title="Compliance Specialist", location="Texas", remote=True)[0]
    assert not kova(title="Compliance Specialist", location="San Francisco Bay Area", remote=True)[0]


import pytest  # noqa: E402


@pytest.mark.parametrize("text,beklenen", [
    ("At least 7 years of experience in banking.", 7),
    ("5+ years in data analysis or a similar role.", 5),
    ("Experience: 6 years in compliance.", 6),
    ("You bring five years of hands-on work with SQL.", 5),
    ("Minimum 3-5 years of relevant experience.", 3),
    ("en az 5 yıl deneyim", 5),
    ("2+ years of experience with Excel.", 2),
    ("Founded 20 years ago, we have grown to 300 people.", None),
    ("We've been fully remote for 10 years.", None),
    ("5 years of experience is a plus.", None),
])
def test_required_years_variants(text, beklenen):
    assert F.required_years(text) == beklenen


def test_five_years_is_rejected():
    job = {"title": "Data Analyst", "description": EN + " 5+ years in data analysis or a similar role."}
    assert "5+ yıl" in F.hard_reject(job, F.U_AVR)


@pytest.mark.parametrize("title", [
    "Associate Counsel", "Digital Sales Representative with Turkish - English", "Snowflake Data Engineer",
    "LLM Engineer — Post-Training (Remote - Turkey)", "Talent Recruiter", "Debt Collections Advisor",
    "Associate (Employee Lifecycle), EMEA HR Operations (m/f/d)", "Pharmacovigilance Associate",
    "Freelance Copywriters & Editors", "Data Scientist", "Associate in Antitrust",
])
def test_unrelated_titles_rejected(title):
    assert F.title_prefilter(title)


@pytest.mark.parametrize("title", [
    "Financial Analyst - AI Trainer", "Associate, Compliance", "Trust & safety specialist, Warsaw",
    "Data Analyst", "Junior Python Developer", "Python Coding AI Trainer", "Remote Audio Tasks – Turkish Language",
    "Business Analyst - Fraud & PCI Risk Solutions", "Junior Reports Developer", "Prompt Engineer - AI Trainer",
])
def test_fitting_titles_kept(title):
    assert F.title_prefilter(title) == ""
