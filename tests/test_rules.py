import pytest

from autonomo_tax import rules


def test_get_returns_value_and_metadata():
    p = rules.get("irpf.state.general_scale", 2025)
    assert p.value[0] == {"up_to": 10000, "rate": 0.10}
    assert p.status == "in_force"
    assert p.source["article"].startswith("art. 63.1")
    assert p.verified["on"].isoformat() == "2026-12-02"
    d = p.to_dict()
    assert d["effective_from"] == "2025-01-01" and d["id"] == "irpf.state.general_scale"


def test_missing_param_and_missing_year_are_clear():
    with pytest.raises(rules.RuleNotFound, match="not found for year 2025"):
        rules.get("irpf.state.nope", 2025)
    with pytest.raises(rules.RuleNotFound, match="No rule files for year 1999"):
        rules.get("irpf.state.general_scale", 1999)


def test_announced_and_unknown_refused_unless_allowed():
    with pytest.raises(rules.RuleUnverified, match="announced"):
        rules.get("activity.test_announced", 2025)
    with pytest.raises(rules.RuleUnverified, match="todo: fixture"):
        rules.get("activity.test_unknown", 2025)
    assert rules.get("activity.test_announced", 2025, allow_unverified=True).value == 1
    assert rules.get("activity.test_unknown", 2025, allow_unverified=True).value is None


def test_pending_convalidation_is_usable():
    p = rules.get("activity.m130.rate", 2027)
    assert p.value == 0.19 and p.status == "pending_convalidation"


def test_unquoted_on_key_is_normalised(tmp_path, monkeypatch):
    d = tmp_path / "2030"
    d.mkdir()
    (d / "x.yaml").write_text(
        "year: 2030\narea: x\nparams:\n  a.b:\n    value: 1\n    status: in_force\n    verified: {by: me, on: 2026-12-02}\n"
    )
    monkeypatch.setenv("AUTONOMO_TAX_RULES_DIR", str(tmp_path))
    rules.clear_cache()
    assert rules.get("a.b", 2030).verified["on"].isoformat() == "2026-12-02"


def test_available_years():
    assert rules.available_years() == [2025, 2026, 2027]
