import pytest

from autonomo_tax.calc.m130 import modelo_130


def pay(*a, **k):
    return modelo_130(2025, *a, **k)["result"]


def test_q1_hand_computed():
    r = pay(1, 10000, 4000)          # net 6000, difficult 300 -> 5700 * 20% = 1140
    assert r["gross_cuota"] == 1140 and r["payment"] == 1140 and r["carry_forward"] == 0


def test_q2_cumulative_with_prior_payment():
    r = pay(2, 20000, 8000, prior_payments=1000)   # 12000-600 = 11400 *.2 = 2280 - 1000
    assert r["payment"] == 1280


def test_difficult_expenses_cap_is_annual_not_per_quarter():
    r = pay(4, 200000, 100000)       # 5% = 5000 > cap 2000 -> base 98000
    assert r["rendimiento_neto_acumulado"] == 98000 and r["payment"] == 19600


def test_never_negative_and_carry():
    r = pay(2, 20000, 8000, prior_payments=3000)
    assert r["payment"] == 0 and r["carry_forward"] == 720
    r = pay(3, 1000, 5000)           # loss
    assert r["payment"] == 0


def test_withholdings_reduce_payment():
    assert pay(2, 20000, 8000, withholdings=280)["payment"] == 2000


def test_deduction_110_3c_cumulative_and_capped():
    r = pay(2, 20000, 8000, prior_payments=1000, prior_year_net=8000)
    assert r["deduction_110_3c"] == 200 and r["payment"] == 1080
    r = pay(2, 20000, 8000, prior_payments=2200, prior_year_net=8000)   # pre = 80 < 200 -> deduction capped
    assert r["deduction_110_3c"] == 80 and r["payment"] == 0
    r = pay(1, 10000, 4000, prior_year_net=10500)   # 50 per quarter
    assert r["payment"] == 1090
    r = pay(1, 10000, 4000, prior_year_net=50000)   # above table: 0
    assert r["payment"] == 1140


def test_rate_2027_comes_from_params_and_warns():
    out = modelo_130(2027, 2, 20000, 8000)
    assert out["result"]["payment"] == 2166           # 11400 * 19%
    assert any("pending_convalidation" in w for w in out["warnings"])


def test_exemption_flag():
    out = modelo_130(2025, 1, 10000, 0, exempt_70pct_withholding=True)
    assert out["result"]["payment"] == 0 and out["result"]["exempt"]
    assert out["sources"][0]["param_id"] == "activity.m130.exemption_70pct_withholding"


def test_bad_quarter():
    with pytest.raises(ValueError):
        modelo_130(2025, 5, 1, 1)


def test_minoracion_casilla_13_tiers_edges_and_above_table():
    from autonomo_tax.calc.m130 import minoracion_casilla_13

    f = lambda x: minoracion_casilla_13(2025, x)["result"]["minoracion_casilla_13"]
    assert [f(9000), f(9000.01), f(10000), f(11000), f(12000), f(12000.01)] == [100, 75, 75, 50, 25, 0]
    assert modelo_130(2025, 1, 10000, 4000, prior_year_net=8000)["result"]["minoracion_casilla_13"] == 100
