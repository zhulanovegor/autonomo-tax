import pytest

from autonomo_tax.calc.cash_plan import cash_plan

PROFILE = {"region": "vc", "clients": [{"name": "main", "country": "AE", "eu": False, "withholds_irpf": False}]}


def test_full_year_hand_computed():
    out = cash_plan(2025, PROFILE, 3000, 500)
    r = out["result"]
    # avg net 2500 -> 2325 -> bracket 3 base 2500 -> 750/month
    assert all(m["reta"] == 750 for m in r["monthly"])
    # each quarter 130 = 997.5 (cumulative 20% of net after 5% difficult expenses)
    assert [q["m130"] for q in r["quarters"]] == [997.5] * 4
    # non-EU client: no output VAT; only input VAT -> nothing to pay
    assert all(q["m303"] == 0 and q["m303_result"] < 0 for q in r["quarters"])
    # IRPF: previo 21000, dj 1050, net 19950; state 2490, regional 1594 -> 4084; minus 130 paid 3990
    assert r["renta_balance_expected"] == 94
    assert r["total_set_aside"] == pytest.approx(3990 + 94, abs=0.1)
    assert out["sources"] and out["warnings"]


def test_alta_mid_year_and_tarifa_plana():
    prof = {**PROFILE, "alta_date": "2025-09-21", "tarifa_plana": {"from": "2025-09-21", "monthly": 80}}
    r = cash_plan(2025, prof, 3000, 500)["result"]
    assert r["active_months"] == 4
    assert [m["month"] for m in r["monthly"]] == [9, 10, 11, 12]
    assert all(m["reta"] == 80 for m in r["monthly"])
    assert r["quarters"][0]["income"] == 0 and r["quarters"][2]["income"] == 3000


def test_domestic_client_generates_303_payment():
    prof = {"region": "vc", "clients": [{"name": "es", "country": "ES"}]}
    r = cash_plan(2025, prof, 1000, 0)["result"]
    assert all(q["m303"] == 630 for q in r["quarters"])      # 3000*21%


def test_list_input_and_regularizacion_estimate():
    r = cash_plan(2025, PROFILE, [3000] * 12, [500] * 12, options={"reta_declared_base": 900})["result"]
    assert r["reta_regularizacion"]["owed"] == (2500 - 900) * 12 * 0.30


def test_set_aside_is_consistent():
    r = cash_plan(2025, PROFILE, 5000, 800)["result"]
    total = sum(m["set_aside_130"] + m["set_aside_303"] for m in r["monthly"])
    assert total == pytest.approx(sum(q["m130"] + q["m303"] for q in r["quarters"]), abs=0.1)


def test_no_active_months_is_error():
    with pytest.raises(ValueError):
        cash_plan(2025, {"region": "vc", "alta_date": "2026-03-01"}, 1000, 0)
