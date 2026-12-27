from app.services.regions import COUNTRIES, signals, summarize


def test_subregions_and_ambiguous_names():
    assert len(COUNTRIES) == 54
    example = {"title": "Study in South Sudan and Guinea-Bissau",
               "sections": ["Abstract", "Materials and methods", "Discussion"]}
    result = signals(example, [
        (1, "Benin City, Nigeria and Niger State. Papua New Guinea, guinea pigs and Côte d'Ivoire."),
        (2, "Nigeria, Equatorial Guinea and the Democratic Republic of the Congo."),
        (3, "Togo and Namibia."),
    ])
    assert result["countries"] == {
        "South Sudan": ["title"], "Guinea-Bissau": ["title"], "Nigeria": ["abstract", "methods"],
        "Côte d’Ivoire": ["abstract"], "Equatorial Guinea": ["methods"],
        "Democratic Republic of the Congo": ["methods"],
    }


def test_multicountry_denominator_and_methods():
    rows = {key: {"domain": "digital", "title": "Test", "url": "", "year": "2024"} for key in "abc"}
    signals_by_id = {
        "a": {"countries": {"Nigeria": ["title"], "Ghana": ["methods"], "Kenya": ["methods"]},
              "africa_term": True},
        "b": {"countries": {}, "africa_term": True},
        "c": {"countries": {"Nigeria": ["abstract"]}, "africa_term": False},
    }
    result = summarize(rows, signals_by_id, rows)
    assert result["regions"]["Western"]["digital"] == 2
    assert result["regions"]["Eastern"]["digital"] == 1
    assert result["matched"] == 2 and result["broad_only"] == 1
    filtered = summarize(rows, signals_by_id, rows, country="Nigeria", methods=True)
    assert filtered["screened"] == 3 and filtered["matched"] == 1
    assert filtered["selected"] == 0 and not filtered["records"]
    assert summarize(rows, signals_by_id, ["a"], domain="devices")["screened"] == 0
    assert summarize(rows, signals_by_id, ["a"], offset=20)["records"] == []
