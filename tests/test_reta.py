import pytest

from autonomo_tax.calc.reta import reta_cuota, reta_regularizacion


def cuota(*a, **k):
    return reta_cuota(2025, *a, **k)["result"]


def test_bracket_and_min_base():
    r = cuota(1000)               # 1000*0.93 = 930 -> bracket 1, base 900, 30%
    assert r["rendimiento_computable"] == 930 and r["base"] == 900 and r["cuota"] == 270
    r = cuota(1500)               # 1395 -> bracket 2
    assert r["base"] == 1200 and r["cuota"] == 360
    r = cuota(5000)               # 4650 -> bracket 3
    assert r["base"] == 2500 and r["cuota"] == 750


def test_chosen_base_inside_and_clamped():
    assert cuota(1500, chosen_base=1500)["cuota"] == 450
    out = reta_cuota(2025, 1500, chosen_base=5000)
    assert out["result"]["base"] == 2000 and out["warnings"]


def test_tarifa_plana_months_and_extension():
    assert cuota(1500, True, plana_month=3)["cuota"] == 80
    assert cuota(1500, True, plana_month=3)["tarifa_plana_applied"]
    assert cuota(1500, True, plana_month=13)["cuota"] == 360
    assert cuota(1500, True, plana_month=13, plana_extension=True)["cuota"] == 80
    assert cuota(1500, True, plana_month=25, plana_extension=True)["cuota"] == 360


def test_year_specific_table():
    assert reta_cuota(2026, 500)["result"]["base"] == 910


def test_regularizacion_owed():
    r = reta_regularizacion(2025, 4, 900, 12000)["result"]   # avg 3000 -> 2790 -> bracket 3 min 2500
    assert r["owed"] == (2500 - 900) * 4 * 0.30 == 1920 and r["refund"] == 0 and r["direction"] == "pay"


def test_regularizacion_refund():
    r = reta_regularizacion(2025, 4, 4000, 6000)["result"]   # avg 1500 -> 1395 -> bracket 2 max 2000
    assert r["refund"] == (4000 - 2000) * 4 * 0.30 and r["owed"] == 0 and r["direction"] == "refund"


def test_regularizacion_monthly_list_and_within_bracket():
    r = reta_regularizacion(2025, 2, [1000, 1500], 3000)["result"]   # avg 1500 -> bracket 2 [1200,2000]
    assert r["owed"] == (1200 - 1000) * 0.30 and r["refund"] == 0
    assert reta_regularizacion(2025, 3, 1500, 4500)["result"]["direction"] == "none"
    with pytest.raises(ValueError):
        reta_regularizacion(2025, 3, [1, 2], 100)


def test_find_bracket_honours_inclusive_flags_and_tables():
    from autonomo_tax.calc.reta import find_bracket

    b = [
        {"table": "reducida", "net_monthly_from": None, "net_monthly_to": 900, "to_inclusive": True, "base_min": 1, "base_max": 2},
        {"table": "reducida", "net_monthly_from": 900, "from_inclusive": False, "net_monthly_to": 1000, "to_inclusive": False, "base_min": 3, "base_max": 4},
        {"table": "general", "net_monthly_from": 1000, "from_inclusive": True, "net_monthly_to": None, "base_min": 5, "base_max": 6},
    ]
    assert find_bracket(b, 900)["base_min"] == 1 and find_bracket(b, 900.01)["base_min"] == 3
    assert find_bracket(b, 1000)["base_min"] == 5 and find_bracket(b, 99999)["base_min"] == 5
    with pytest.raises(ValueError):
        find_bracket(b, 950, table="general")


def test_computable_input_skips_generic_deduction_and_exposes_bracket_limits():
    r = reta_cuota(2025, 1500, computable=True)["result"]
    assert r["rendimiento_computable"] == 1500 and r["base_cotizacion_min"] == 1200 and r["base_cotizacion_max"] == 2000
