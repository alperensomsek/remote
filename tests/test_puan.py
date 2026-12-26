import eslestirici as E


def _kural(title, desc, kova="Uzaktan · Avrupa/Dünya"):
    return E.Eslestirici(ai=False).kural_puani({"title": title, "description": desc}, kova, None)


def test_turkish_in_language_list_is_not_a_turkish_job():
    desc = "We support German, French, Turkish, Polish and Dutch customers. You write English copy."
    assert "Türkçe" not in _kural("Copy Editor", desc)["etiket"]
    assert "Türkçe" in _kural("Analyst", "Native Turkish speaker required.")["etiket"]


def test_unknown_tools_are_penalised():
    base = _kural("Data Analyst", "SQL and Python reporting.")
    many = _kural("Data Analyst", "SQL and Python reporting. Workday, NetSuite, Tableau, Snowflake and dbt required.")
    assert many["bonus"] <= base["bonus"] - 15
