from autonomo_tax.calc.m303 import modelo_303


def r303(*a, **k):
    return modelo_303(2025, *a, **k, region="vc")["result"]


def test_non_eu_b2b_service_no_output_vat_but_input_vat_deductible():
    r = r303(1, [{"base": 5000, "kind": "non_eu_b2b"}], [{"base": 1000, "rate": "general"}])
    assert r["devengado"] == 0 and r["deducible"] == 210
    assert r["resultado"] == -210 and r["mode"] == "a_compensar" and r["not_subject_base"] == 5000


def test_q4_negative_can_be_refunded():
    r = r303(4, [{"base": 5000, "kind": "non_eu_b2b"}], [{"base": 1000}])
    assert r["mode"] == "a_devolver_solicitable" and r["resultado"] == -210


def test_domestic_sale_and_purchase():
    r = r303(2, [{"base": 1000, "rate": "general"}, {"base": 100, "rate": "reduced"}], [{"base": 500}])
    assert r["devengado"] == 220 and r["deducible"] == 105 and r["resultado"] == 115 and r["mode"] == "a_ingresar"


def test_reverse_charge_nets_to_zero_when_fully_deductible():
    r = r303(1, [], [{"base": 1000, "kind": "eu_reverse_charge"}])
    assert r["devengado"] == 210 and r["deducible"] == 210 and r["resultado"] == 0


def test_reverse_charge_partial_deduction_leaves_cost():
    r = r303(1, [], [{"base": 1000, "kind": "eu_reverse_charge", "deductible_pct": 0.5}])
    assert r["resultado"] == 105


def test_explicit_invoice_vat_and_carry_in():
    r = r303(2, [{"base": 1000}], [{"base": 1000, "vat": 100}], carry_in=50)
    assert r["resultado"] == 210 - 100 - 50


def test_carry_out_accumulates():
    r = r303(2, [], [{"base": 1000}], carry_in=210)
    assert r["resultado"] == -420 and r["carry_out"] == 420


def test_numeric_rate_and_exempt_sale():
    r = r303(1, [{"base": 100, "rate": 0.05}, {"base": 999, "kind": "export"}], [])
    assert r["devengado"] == 5 and r["exempt_base"] == 999


def test_sources_cite_art_69_and_94_when_used():
    out = modelo_303(2025, 1, [{"base": 100, "kind": "eu_b2b"}], [{"base": 10}], region="vc")
    ids = {s["param_id"] for s in out["sources"]}
    assert {"iva.place_of_supply_b2b_services", "iva.deduction_right_non_subject_exports"} <= ids
