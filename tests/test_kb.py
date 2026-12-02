from autonomo_tax import api, kb


def test_loads_fixture_kb():
    assert {d["id"] for d in kb.load_deductions()} == {"vehicle", "gym", "software", "health_insurance"}
    assert {t["id"] for t in kb.load_topics()} == {"iva-non-eu", "tarifa-plana"}


def test_accent_insensitive_and_synonyms():
    assert kb.search("vehículo")[0]["id"] == "vehicle"
    assert kb.search("vehiculo")[0]["id"] == "vehicle"
    assert kb.search("coche")[0]["id"] == "vehicle"
    assert kb.search("бензин")[0]["id"] == "vehicle"
    assert kb.search("спортзал")[0]["id"] == "gym"
    assert kb.search("gimnasio")[0]["id"] == "gym"
    assert kb.search("seguro médico")[0]["id"] == "health_insurance"
    assert kb.search("страховка")[0]["id"] == "health_insurance"


def test_topic_search_russian_and_spanish():
    top = kb.search("НДС клиент вне ЕС", kinds=("topic",))
    assert top and top[0]["id"] == "iva-non-eu"
    assert kb.search("tarifa plana", kinds=("topic",))[0]["id"] == "tarifa-plana"


def test_check_expense_returns_verdict_and_citations():
    out = kb.check_expense("gasolina del coche")
    assert out["result"]["id"] == "vehicle" and out["result"]["verdict"] == "depends"
    urls = {s.get("url") for s in out["sources"]}
    assert "https://example.invalid/dgt" in urls and any(s.get("boe_id") for s in out["sources"])


def test_check_expense_unknown_does_not_guess():
    out = api.check_expense("xyzzy plugh")
    assert out["result"]["verdict"] == "unknown" and out["sources"] == []


def test_absent_kb_is_graceful(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTONOMO_TAX_KB_DIR", str(tmp_path / "nothing"))
    kb.clear_cache()
    assert kb.search("coche") == []
    assert api.check_expense("coche")["result"]["verdict"] == "unknown"
    assert api.search_kb("coche")["warnings"]
