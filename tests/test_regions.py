"""Region handling: 15 common-regime codes, no hidden default region, out-of-scope regions, missing regional rules, Canarias (IGIC)."""
import re
import shutil
from pathlib import Path

import pytest

from autonomo_tax import api, regions, rules, server
from autonomo_tax.regions import RegionError

FIX_RULES = Path(__file__).parent / "fixtures" / "rules"
REAL_REGIONS = rules.DEFAULT_RULES_DIR / "regions.yaml"
CODES = ["an", "ar", "as", "ib", "cn", "cb", "cl", "cm", "ct", "ex", "ga", "md", "mc", "ri", "vc"]
BASE = dict(incomes=40000, expenses=[{"amount": 8000}, {"amount": 3000, "kind": "reta"}])


def _rules_copy_with_regions(tmp_path, monkeypatch, codes=("an", "cn")):
    """Fixture rules + irpf_<code>.yaml cloned from the fake irpf_vc.yaml (proves the engine is region-generic)."""
    dst = tmp_path / "rules"
    shutil.copytree(FIX_RULES, dst)
    for ydir in dst.iterdir():
        src = ydir / "irpf_vc.yaml"
        if src.is_file():
            for c in codes:
                (ydir / f"irpf_{c}.yaml").write_text(src.read_text(encoding="utf-8").replace("irpf.vc.", f"irpf.{c}."), encoding="utf-8")
    monkeypatch.setenv("AUTONOMO_TAX_RULES_DIR", str(dst))
    rules.clear_cache()
    return dst


# ------------------------------------------------------------------ regions.yaml
def test_regions_yaml_has_the_15_contract_codes():
    import yaml
    reg = yaml.safe_load(REAL_REGIONS.read_text(encoding="utf-8"))["regions"]
    assert sorted(reg) == sorted(CODES)
    assert all(v["name"] for v in reg.values())
    assert all("boe_id" in v for v in reg.values())          # placeholder null until filled in
    assert reg["cn"]["indirect_tax"] == "igic" and all(v["indirect_tax"] == "iva" for c, v in reg.items() if c != "cn")


def test_valid_codes_work_without_regions_file_in_rules_dir():
    # conftest points RULES_DIR at fixtures (no regions.yaml there): falls back to the packaged file
    assert regions.valid_codes() == sorted(CODES)


@pytest.mark.parametrize("raw,code", [("VC", "vc"), (" an ", "an"), ("Comunitat Valenciana", "vc"), ("cataluña", "ct"), ("state_only", "state_only")])
def test_resolve_accepts_codes_names_case_insensitive(raw, code):
    assert regions.resolve(raw) == code


def test_missing_region_is_an_error_asking_for_it():
    with pytest.raises(RegionError, match=r"No region given.*profile.yaml.*region=<code>"):
        regions.resolve(None)
    with pytest.raises(RegionError):
        regions.resolve("  ")


def test_unknown_region_lists_valid_codes():
    with pytest.raises(RegionError, match=r"Unknown region 'xx'.*vc \(Comunitat Valenciana\)"):
        regions.resolve("xx")


@pytest.mark.parametrize("name,why", [("pv", "foral"), ("País Vasco", "foral"), ("Euskadi", "foral"), ("Navarra", "foral"),
                                      ("ceuta", "bonificación"), ("Melilla", "IPSI")])
def test_out_of_scope_regions_explain_why(name, why):
    with pytest.raises(RegionError, match=rf"out of scope.*{why}"):
        regions.resolve(name)


# ------------------------------------------------------------------ no hidden default
def test_irpf_annual_without_region_errors_instead_of_defaulting_to_vc():
    with pytest.raises(RegionError, match="No region given"):
        api.irpf_annual(2025, None, **BASE)


def test_region_from_profile_or_call():
    a = api.irpf_annual(2025, {"region": "vc"}, **BASE)
    b = api.irpf_annual(2025, None, **BASE, region="vc")
    assert a["region"] == b["region"] == "vc" and a["result"]["cuota_diferencial"] == b["result"]["cuota_diferencial"]


def test_call_region_overrides_profile_region():
    out = api.irpf_annual(2025, {"region": "an"}, **BASE, region="vc")
    assert out["region"] == "vc"


def test_other_tools_do_not_default_either():
    with pytest.raises(RegionError):
        api.modelo_303(2025, 1, [{"base": 100}], [])
    with pytest.raises(RegionError):
        api.cash_plan(2025, {"clients": [{"name": "x", "country": "ES"}]}, 1000, 0)
    with pytest.raises(RegionError):
        api.minimo_personal_familiar(2025)


def test_modelo_130_and_reta_do_not_need_a_region():
    assert api.modelo_130(2025, 2, 20000, 8000, 1000)["result"]["payment"] == 1280
    assert api.reta_cuota(2025, 1500, tarifa_plana=False)["result"]
    with pytest.raises(RegionError):                           # ...but a given region is still validated
        api.modelo_130(2025, 2, 20000, 8000, 1000, profile={"region": "pv"})


def test_mcp_layer_turns_region_errors_into_error_payloads():
    out = server._safe(api.irpf_annual)(2025, None, **BASE)
    assert out["error"]["type"] == "RegionError" and "region" in out["error"]["message"] and out["result"] is None
    out = server._safe(api.irpf_annual)(2025, None, **BASE, region="navarra")
    assert out["error"]["type"] == "RegionError" and "out of scope" in out["error"]["message"]


# ------------------------------------------------------------------ valid region, rules file missing
def test_valid_region_without_rules_file_fails_clearly():
    with pytest.raises(RegionError, match=r"Region 'ga' \(Galicia\).*no IRPF rules for 2025.*irpf_ga\.yaml.*state_only"):
        api.irpf_annual(2025, None, **BASE, region="ga")
    with pytest.raises(RegionError, match="irpf_ga.yaml"):
        api.minimo_personal_familiar(2025, "ga")
    with pytest.raises(RegionError, match="irpf_ga.yaml"):
        api.cuotas_integras(2025, "ga", 20000, 0, 5000, 5000)


def test_state_only_works_with_warning_when_no_regional_file():
    out = api.irpf_annual(2025, None, **BASE, region="state_only")
    assert out["result"]["individual"]["cuota_integra_autonomica"] is None
    assert any("state_only" in w for w in out["warnings"])


def test_region_with_rules_file_runs_same_engine(tmp_path, monkeypatch):
    _rules_copy_with_regions(tmp_path, monkeypatch)
    vc = api.irpf_annual(2025, None, **BASE, region="vc")["result"]
    an = api.irpf_annual(2025, None, **BASE, region="an")
    assert an["region"] == "an" and an["result"]["cuota_diferencial"] == vc["cuota_diferencial"]
    assert all(s["param_id"].startswith(("irpf.an.", "irpf.state.", "activity.", "reta.", "iva.", "calendar."))
               for s in an["sources"])


# ------------------------------------------------------------------ Canarias: IGIC
def test_modelo_303_refuses_for_canarias():
    with pytest.raises(RegionError, match=r"(?s)modelo_303.*cn.*Canarias.*IGIC.*Modelo 420"):
        api.modelo_303(2025, 1, [{"base": 100}], [], profile={"region": "cn"})
    out = server._safe(api.modelo_303)(2025, 1, [{"base": 100}], [], region="cn")
    assert out["error"]["type"] == "RegionError" and "420" in out["error"]["message"]


def test_modelo_303_works_for_other_regions():
    r = api.modelo_303(2025, 1, [{"base": 1000, "kind": "domestic"}], [], region="vc")["result"]
    assert r["resultado"] == 210


def test_cash_plan_skips_iva_for_canarias_with_warning(tmp_path, monkeypatch):
    _rules_copy_with_regions(tmp_path, monkeypatch)
    prof = {"region": "cn", "clients": [{"name": "es", "country": "ES"}]}
    out = api.cash_plan(2025, prof, 1000, 0)
    assert all(q["m303"] == 0 and q["m303_mode"] == "skipped_igic" for q in out["result"]["quarters"])
    assert any("IGIC" in w and "Modelo 420" in w for w in out["warnings"])
    es = api.cash_plan(2025, {**prof, "region": "an"}, 1000, 0)
    assert all(q["m303"] == 630 for q in es["result"]["quarters"])      # same profile elsewhere: IVA 21% on 3000
