"""Adapter contract (tests/golden/adapters.py) and the real-rules behaviours the golden cases rely on."""
import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
if "golden_adapters" in sys.modules:
    adapters = sys.modules["golden_adapters"]
else:
    _spec = importlib.util.spec_from_file_location("golden_adapters", HERE / "golden" / "adapters.py")
    adapters = importlib.util.module_from_spec(_spec)
    sys.modules["golden_adapters"] = adapters
    _spec.loader.exec_module(adapters)

from autonomo_tax import api  # noqa: E402


def case(tool, inputs, expected=None, year=2025):
    return {"id": "t", "tool": tool, "year": year, "inputs": inputs, "expected": expected or {}}


def test_unknown_input_keys_raise_instead_of_being_dropped():
    with pytest.raises(adapters.AdapterError, match="unknown input keys"):
        adapters.adapt(case("reta_cuota", {"rendimiento_neto_mensual_computable": 1000, "tabla": "general", "typo_key": 1}))
    with pytest.raises(adapters.AdapterError, match="unknown input keys"):
        adapters.adapt(case("modelo_130", {"rendimientos_netos_ejercicio_anterior": 9000, "trimestre": "cualquiera", "x": 1}))
    with pytest.raises(adapters.AdapterError, match="unknown keys"):
        adapters.adapt(case("irpf_annual", {"region": "vc", "tributacion": "individual", "contribuyente": {"edad": 40, "altura": 1}}))
    with pytest.raises(adapters.AdapterError, match="unknown input keys"):
        adapters.adapt(case("irpf_annual", {"region": "vc", "tributacion": "individual", "algo_nuevo": 1}))


def test_unknown_values_and_shapes_raise():
    with pytest.raises(adapters.AdapterError, match="tributacion"):
        adapters.adapt(case("irpf_annual", {"region": "vc", "tributacion": "rara"}))
    with pytest.raises(adapters.AdapterError, match="reparto"):
        adapters.adapt(case("irpf_annual", {"region": "vc", "tributacion": "individual", "reparto_descendientes": "33%_cada"}))
    with pytest.raises(adapters.AdapterError, match="not recognised"):
        adapters.adapt(case("irpf_annual", {"region": "vc"}))
    with pytest.raises(adapters.Unsupported):
        adapters.adapt(case("modelo_303", {}))
    with pytest.raises(adapters.Unsupported):
        adapters.adapt(case("irpf_annual", {"region": "state_only", "base_imponible_general": 1}))


@pytest.mark.real_rules
def test_other_regions_compute_autonomic_part_when_rules_exist():
    # Aragón rules exist (data/rules/<year>/irpf_ar.yaml); Aragón uses the state mínimos (art. 56.3 LIRPF).
    c = case("irpf_annual", {"region": "aragon", "tributacion": "individual", "contribuyente": {"edad": 40}},
             {"minimo_personal_familiar_estatal": 5550, "minimo_personal_familiar_autonomico": 5550})
    call = adapters.adapt(c)
    assert call.xfail_keys == {}
    assert call.kwargs["region"] == "ar"
    out = call.fn(**call.kwargs)["result"]
    assert out["minimo_personal_familiar_estatal"] == 5550 and out["minimo_personal_familiar_autonomico"] == 5550


@pytest.mark.real_rules
def test_vc_region_is_computed_fully_no_xfail():
    c = case("irpf_annual", {"region": "vc", "tributacion": "individual", "contribuyente": {"edad": 70}},
             {"minimo_personal_familiar_estatal": 5550 + 1150, "minimo_personal_familiar_autonomico": 6105 + 1265})
    call = adapters.adapt(c)
    assert call.xfail_keys == {}
    out = call.fn(**call.kwargs)["result"]
    assert out["minimo_personal_familiar_autonomico"] == 6105 + 1265


@pytest.mark.real_rules
def test_real_2026_pending_params_listed_and_fallback_switches_to_fallback_value():
    default = api.modelo_130(2026, 2, 20000, 8000)
    assert default["result"]["rendimiento_neto_acumulado"] == 10800            # 12000 - 10% (cap 3,000 not reached)
    joined = " | ".join(default["warnings"])
    for pid in ("activity.eds.difficult_expenses_pct", "activity.eds.difficult_expenses_cap"):
        assert pid in joined and "pending_convalidation" in joined
    fb = api.modelo_130(2026, 2, 20000, 8000, use_fallback=True)
    assert fb["result"]["rendimiento_neto_acumulado"] == 11400                  # 12000 - 5%
    assert "use_fallback=True" in " | ".join(fb["warnings"])
    # cap: 10% of 100,000 = 10,000 -> capped at 3,000 (RDL 43/2026) vs 2,000 (fallback)
    assert api.modelo_130(2026, 4, 200000, 100000)["result"]["rendimiento_neto_acumulado"] == 97000
    assert api.modelo_130(2026, 4, 200000, 100000, use_fallback=True)["result"]["rendimiento_neto_acumulado"] == 98000
    irpf = api.irpf_annual(2026, None, 40000, [{"amount": 8000}], use_fallback=True, region="state_only")
    assert irpf["result"]["gastos_dificil_justificacion"] == 1600
    assert api.irpf_annual(2026, None, 40000, [{"amount": 8000}], region="state_only")["result"]["gastos_dificil_justificacion"] == 3000


@pytest.mark.real_rules
def test_real_2025_has_no_pending_warning_and_valencia_minimos_are_used():
    out = api.irpf_annual(2025, None, 40000, [{"amount": 8000}], region="vc")
    assert not any("pending_convalidation" in w for w in out["warnings"])
    assert out["result"]["minimo_personal_familiar_estatal"] == 5550
    assert out["result"]["minimo_personal_familiar_autonomico"] == 6105


@pytest.mark.real_rules
def test_real_reta_brackets_tables_and_inclusive_edges():
    c = lambda x, **k: api.reta_cuota(2026, x, tarifa_plana=False, computable=True, **k)["result"]
    assert c(1166.70)["base_cotizacion_min"] == 950.98 and c(1166.70)["bracket"]["table"] == "general"   # from_inclusive
    assert c(1166.69)["base_cotizacion_min"] == 849.67 and c(1166.69)["bracket"]["table"] == "reducida"
    assert c(900)["bracket"]["tramo"] == 2 and c(900.01)["bracket"]["tramo"] == 3
    assert c(6000)["bracket"]["tramo"] == 11 and c(6000.01)["bracket"]["tramo"] == 12
    with pytest.raises(ValueError, match="table"):
        c(800, table="general")
    # not computable: the 7% generic deduction is applied first (1300 * 0.93 = 1209 -> general tramo 1)
    r = api.reta_cuota(2026, 1300, tarifa_plana=False)["result"]
    assert r["rendimiento_computable"] == 1209 and r["base_cotizacion_min"] == 950.98 and r["rate"] == pytest.approx(0.315)
