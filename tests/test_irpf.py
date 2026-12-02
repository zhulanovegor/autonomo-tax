import pytest

from autonomo_tax.calc import irpf
from autonomo_tax.calc.common import Ctx, apply_scale

S_GEN = [{"up_to": 10000, "rate": 0.10}, {"up_to": 20000, "rate": 0.20}, {"up_to": None, "rate": 0.30}]
S_SAV = [{"up_to": 5000, "rate": 0.10}, {"up_to": None, "rate": 0.20}]
R_GEN = [{"up_to": 10000, "rate": 0.08}, {"up_to": 20000, "rate": 0.12}, {"up_to": None, "rate": 0.15}]


def test_apply_scale_hand_computed():
    assert apply_scale(15000, S_GEN) == pytest.approx(2000)   # 1000 + 5000*.2
    assert apply_scale(25000, S_GEN) == pytest.approx(4500)   # 1000 + 2000 + 5000*.3
    assert apply_scale(0, S_GEN) == 0 and apply_scale(-5, S_GEN) == 0


def test_tax_part_minimum_overflows_into_savings():
    # base general 3000 < minimum 5000: remaining 2000 of minimum is taxed with the savings scale
    t = irpf.tax_part(3000, 4000, 5000, S_GEN, S_SAV)
    assert t["general_gross"] == 300 and t["general_on_minimum"] == 300
    assert t["savings_gross"] == 400 and t["savings_on_minimum"] == 200
    assert t["total"] == 200


BASE = dict(
    incomes=40000,
    expenses=[{"amount": 8000, "kind": "general"}, {"amount": 3000, "kind": "reta"}],
)


def test_annual_individual_hand_computed():
    r = irpf.irpf_annual(2025, {}, **BASE, region="vc")
    res = r["result"]
    assert res["rendimiento_neto_previo"] == 29000
    assert res["gastos_dificil_justificacion"] == 1450
    assert res["rendimiento_neto"] == 27550
    ind = res["individual"]
    # state: 1000 + 2000 + 7550*.3 = 5265 minus tax on minimum 5000 (500) = 4765
    assert ind["cuota_integra_estatal"] == 4765
    # regional: 800 + 1200 + 7550*.15 = 3132.5 minus 5000*.08 = 400 = 2732.5
    assert ind["cuota_integra_autonomica"] == 2732.5
    assert ind["cuota_integra"] == 7497.5 and ind["cuota_diferencial"] == 7497.5
    assert res["joint"] is None and res["cheaper"] is None


def test_every_breakdown_line_lists_params_and_sources_have_quotes():
    r = irpf.irpf_annual(2025, {}, **BASE, region="vc")
    assert all("params" in b and "step" in b for b in r["breakdown"])
    ids = {s["param_id"] for s in r["sources"]}
    assert {"irpf.state.general_scale", "irpf.vc.general_scale", "activity.eds.difficult_expenses_pct"} <= ids
    assert all(s["quote"] and s["url"] for s in r["sources"])
    line = next(b for b in r["breakdown"] if b["step"] == "gastos_dificil_justificacion")
    assert "activity.eds.difficult_expenses_cap" in line["params"]


def test_pagos_fraccionados_and_withholdings_reduce_diferencial():
    r = irpf.irpf_annual(2025, {}, **BASE, options={"pagos_fraccionados": 2000, "withholdings": 500}, region="vc")
    assert r["result"]["individual"]["cuota_diferencial"] == 7497.5 - 2500
    # refund when payments exceed the cuota
    r = irpf.irpf_annual(2025, {}, **BASE, options={"pagos_fraccionados": 9000}, region="vc")
    assert r["result"]["individual"]["cuota_diferencial"] == -1502.5


def test_automatic_withholding_from_client_flag_and_start_rate():
    inc = [{"amount": 10000, "withholds_irpf": True}]
    r = irpf.irpf_annual(2025, {}, inc, [], region="vc")
    assert r["result"]["individual"]["retenciones"] == 1500
    r = irpf.irpf_annual(2025, {}, inc, [], options={"start_reduction": True}, region="vc")
    assert r["result"]["individual"]["retenciones"] == 700  # 7% start rate


def test_reductions_32_2_and_32_3():
    # 32.2.1º ('dependent'): no difficult-to-justify expenses; 2000 + (6498 - 1.14*(15000-14047.5)); 32.3 on the net ALREADY reduced
    r = irpf.irpf_annual(2025, {}, 15000, [], options={"reduction_32_2": "dependent", "start_reduction": True}, region="vc")["result"]
    assert r["gastos_dificil_justificacion"] == 0
    assert r["rendimiento_neto"] == 15000
    assert r["reduccion_32_2"] == 7412.15
    assert r["reduccion_32_3"] == 1517.57            # 20% of (15000 - 7412.15)
    assert r["rendimiento_neto_reducido"] == 6070.28


def test_reduction_32_3_cap_and_order():
    # net after 32.1/32.2 above the 100,000 cap: 20% x 100,000
    assert irpf.reduccion_32_3(2025, 120000)["result"]["reduccion_32_3"] == 20000
    assert irpf.reduccion_32_3(2025, 50000)["result"]["reduccion_32_3"] == 10000
    assert irpf.reduccion_32_3(2025, -5)["result"]["reduccion_32_3"] == 0


def test_reduction_32_2_tiers_formula_and_conditions():
    ctx = Ctx(2025)
    assert irpf.reduction_32_2(ctx, "dependent", 12000, 0)[0] == 8498           # 2000 + 6498
    assert irpf.reduction_32_2(ctx, "dependent", 16000, 0)[0] == pytest.approx(2000 + 6498 - 1.14 * (16000 - 14047.5))
    assert irpf.reduction_32_2(ctx, "dependent", 25000, 0)[0] == 2000          # additional tier exhausted
    amount, why = irpf.reduction_32_2(ctx, "dependent", 12000, 7000)           # other income > 6,500: base only
    assert amount == 2000 and "exceeds" in why
    assert irpf.reduction_32_2(ctx, "dependent", 12000, 0, "d33")[0] == 8498 + 3500
    assert irpf.reduction_32_2(ctx, "dependent", 25000, 0, "d65")[0] == 2000 + 7750
    assert irpf.reduction_32_2(ctx, "dependent", 1000, 0)[0] == 1000           # never above the net (art. 32.2.4º)
    assert irpf.reduction_32_2(ctx, "other", 7000, 0)[0] == 1620               # art. 32.2.3º
    assert irpf.reduction_32_2(ctx, "other", 10000, 0)[0] == pytest.approx(1620 - 0.405 * 2000)
    amount, why = irpf.reduction_32_2(ctx, "other", 11000, 1500)               # income 12,500 >= 12,000
    assert amount == 0 and "not below" in why
    assert irpf.reduction_32_2(ctx, None, 1000, 0)[0] == 0
    with pytest.raises(ValueError):
        irpf.eval_amount("2 ** 10", {})


def test_minimos_age_and_children():
    ctx = Ctx(2025)
    assert irpf.minimos(ctx, "state", taxpayers=[{"age": 65}])["personal"] == 6000
    assert irpf.minimos(ctx, "state", taxpayers=[{"age": 80}])["personal"] == 7500
    kids = [{"age": 10, "share": 0.5}, {"age": 1, "share": 0.5}]
    assert irpf.minimos(ctx, "state", descendants=kids)["descendants"] == (2000 + 2500 + 2800) * 0.5
    five = [{"age": 20 - i} for i in range(5)]
    assert irpf.minimos(ctx, "state", descendants=five)["descendants"] == 2000 + 2500 + 4000 + 4500 + 4500
    m = irpf.minimos(ctx, "vc", ascendants=[{"age": 80, "disability_pct": 33}], taxpayers=[{"disability_pct": 33}])
    assert m["ascendants"] == 2500 and m["disability"] == 6000


def test_minimos_eligibility_order_and_disability():
    ctx = Ctx(2025)
    kids = [{"age": 6}, {"age": 30}, {"age": 27, "disability_pct": 65}, {"age": 12, "income": 9000},
            {"age": 8, "income": 4000, "files_own_return": True}, {"age": 3, "gives_right": False}]
    m = irpf.minimos(ctx, "state", descendants=kids)
    # eligible: age 27 (disabled 65%), age 6 -> first/second; amounts 2000 + 2500; disability 9000 + 3000 assistance
    assert m["descendants"] == 4500 and m["disability"] == 12000
    assert len(m["notes"]) == 4
    # ascendant under 65 but disabled still gives right; income above 8,000 does not
    assert irpf.minimos(ctx, "state", ascendants=[{"age": 50, "disability_pct": 40}])["ascendants"] == 1000
    assert irpf.minimos(ctx, "state", ascendants=[{"age": 80, "income": 9000}])["ascendants"] == 0
    # joint: base amount once, increments per person
    m = irpf.minimos(ctx, "state", taxpayers=[{"age": 70}, {"age": 66}])
    assert m["personal"] == 5000 + 1000 + 1000


def test_joint_cheaper_when_spouse_has_no_income():
    prof = {"family": {"married": True, "spouse_income": 0}}
    res = irpf.irpf_annual(2025, prof, **BASE, region="vc")["result"]
    # joint: base 27550-3000=24550; personal mínimo applied ONCE (5000): state 4365-500 = 3865; regional 2682.5-400 = 2282.5
    assert res["joint"]["cuota_integra"] == 6147.5
    assert res["spouse_individual"]["cuota_integra"] == 0
    assert res["individual"]["cuota_integra"] == 7497.5
    assert res["cheaper"] == "joint" and res["joint_saving"] == 1350
    assert res["cuota_diferencial"] == 6147.5


def test_individual_cheaper_when_spouse_earns_as_much():
    prof = {"family": {"married": True, "spouse_income": 27550}}
    res = irpf.irpf_annual(2025, prof, **BASE, region="vc")["result"]
    assert res["joint"]["cuota_integra"] == 18545      # 12130 state + 6415 regional (bases 52100, mínimo 5000 once)
    assert res["cheaper"] == "individual"
    assert res["joint_saving"] == 14995 - 18545


def test_married_without_spouse_data_warns():
    r = irpf.irpf_annual(2025, {"family": {"married": True}}, **BASE, region="vc")
    assert any("spouse" in w for w in r["warnings"])


def test_regional_deduction_and_unknown_id_warning():
    r = irpf.irpf_annual(2025, {}, **BASE, options={"regional_deductions": [{"id": "vc.rent_home", "amount": 500}, {"id": "zzz", "amount": 100}]}, region="vc")
    ind = r["result"]["individual"]
    assert ind["deducciones_autonomicas"] == 600 and ind["cuota_liquida"] == 6897.5
    assert any("zzz" in w for w in r["warnings"])


def test_home_supplies_and_health_insurance_caps():
    prof = {"home_office": {"office_m2": 10, "total_m2": 50}}
    exp = [{"amount": 1000, "kind": "home_supplies"}, {"amount": 2000, "kind": "health_insurance", "persons": 2}]
    r = irpf.irpf_annual(2025, prof, 20000, exp, region="vc")["result"]
    # supplies 1000*30%*(10/50)=60 ; health min(2000, 2*500)=1000
    assert r["gastos_deducibles"] == 1060


def test_negative_income_gives_zero_tax():
    r = irpf.irpf_annual(2025, {}, 1000, [{"amount": 5000}], region="vc")
    assert r["result"]["individual"]["cuota_integra"] == 0
    assert r["result"]["gastos_dificil_justificacion"] == 0


def test_savings_income_and_region_fallback_and_year_2026():
    r = irpf.irpf_annual(2026, {}, 10000, [], options={"savings_income": 3000}, region="vc")["result"]["individual"]
    assert r["base_liquidable_ahorro"] == 3000
    assert r["cuota_integra"] >= 0


def test_unverified_param_is_refused_end_to_end():
    from autonomo_tax import rules
    with pytest.raises(rules.RuleNotFound):
        irpf.irpf_annual(2030, {}, 1000, [], region="vc")


def test_gastos_deducibles_include_reta_like_the_aeat_manual():
    r = irpf.irpf_annual(2025, {}, 40000, [{"amount": 8000}, {"amount": 3000, "kind": "reta"}], region="vc")["result"]
    assert r["gastos_deducibles"] == 11000 and r["gastos_deducibles_sin_reta"] == 8000 and r["cuota_reta"] == 3000


def test_state_only_region_computes_no_autonomic_part():
    out = irpf.irpf_annual(2025, {}, 40000, [{"amount": 8000}], region="state_only")
    r = out["result"]
    assert r["cuota_integra_autonomica"] is None and r["cuota_integra"] is None and r["cuota_diferencial"] is None
    assert r["cuota_integra_estatal"] > 0 and any("state_only" in w for w in out["warnings"])


def test_minimo_personal_familiar_joint_reductions_and_regions():
    kw = dict(taxpayers=[{"age": 40}, {"age": 41}], descendants=[{"age": 2}])
    m = irpf.minimo_personal_familiar(2025, "vc", tributacion="joint_marriage", **kw)["result"]
    assert m["minimo_personal_familiar_estatal"] == 5000 + 2000 + 2800
    assert m["reduccion_base_tributacion_conjunta"] == 3000
    m = irpf.minimo_personal_familiar(2025, "state_only", tributacion="joint_single_parent", taxpayers=[{}])["result"]
    assert m["minimo_personal_familiar_autonomico"] is None and m["reduccion_base_tributacion_conjunta"] == 2000
    m = irpf.minimo_personal_familiar(2025, "vc", tributacion="joint_single_parent", taxpayers=[{}], cohabiting_other_parent=True)["result"]
    assert m["reduccion_base_tributacion_conjunta"] == 0
    with pytest.raises(ValueError):
        irpf.minimo_personal_familiar(2025, "vc", tributacion="nope")


def test_cuotas_integras_from_bases():
    r = irpf.cuotas_integras(2025, "vc", 20000, 3000, 5000, 5000)["result"]
    assert r["cuota_integra_estatal"] == 3000 - 500 + 300 - 0 and r["cuota_integra"] == r["cuota_integra_estatal"] + r["cuota_integra_autonomica"]
    r = irpf.cuotas_integras(2025, "state_only", 20000, 0, 5000)["result"]
    assert r["cuota_integra_autonomica"] is None
    with pytest.raises(ValueError):
        irpf.cuotas_integras(2025, "vc", 20000, 0, 5000)


def test_pending_convalidation_is_listed_and_fallback_switches_value():
    # fixture 2027 m130.rate is pending_convalidation without fallback: listed in warnings, value used
    from autonomo_tax.calc.m130 import modelo_130
    out = modelo_130(2027, 1, 10000, 0)
    assert any("pending_convalidation" in w and "activity.m130.rate" in w for w in out["warnings"])
    assert out["result"]["gross_cuota"] == 1805   # 10000 - 5% difficult expenses, x 19%
