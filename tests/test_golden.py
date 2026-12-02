"""Runs every tests/golden/cases/**/*.yaml case (format: tests/golden/README.md) against the REAL rules in data/rules.

tests/fixtures/golden_example.yaml is a loader self-test on fake fixture rules.
"""
import importlib.util
import sys
from pathlib import Path

import pytest
import yaml

from autonomo_tax import api, rules

HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("golden_adapters", HERE / "golden" / "adapters.py")
adapters = importlib.util.module_from_spec(_spec)
sys.modules["golden_adapters"] = adapters
_spec.loader.exec_module(adapters)
FIX_RULES = HERE / "fixtures" / "rules"

TOOLS = {
    "irpf_annual": api.irpf_annual, "modelo_130": api.modelo_130, "modelo_303": api.modelo_303,
    "reta_cuota": api.reta_cuota, "reta_regularizacion": api.reta_regularizacion,
}


def load_cases(path: Path) -> list[dict]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    cases = doc if isinstance(doc, list) else (doc.get("cases") or [doc])
    for c in cases:
        c.setdefault("id", path.stem)
    return cases


def _compare(case: dict, result: dict, xfail_keys: dict[str, str]) -> list[str]:
    tol = float(case.get("tolerance", 1.0))
    problems = []
    for key, expected in (case.get("expected") or {}).items():
        if key in xfail_keys:
            continue
        if key not in result:
            problems.append(f"{key}: not in result (keys: {sorted(result)})")
        elif result[key] is None:
            problems.append(f"{key}: engine returned None, expected {expected}")
        elif abs(float(result[key]) - float(expected)) > tol:
            problems.append(f"{key}: got {result[key]}, expected {expected} (tol {tol})")
    return problems


def run_case(case: dict, adapt: bool = False) -> None:
    """adapt=False: `inputs` are exact kwargs of the api tool (loader self-tests on fixture rules).
    adapt=True: descriptive inputs go through tests/golden/adapters.py (real golden cases)."""
    cid = case["id"]
    if case.get("skip_reason"):
        pytest.xfail(f"{cid}: {case['skip_reason']}")
    xfail_keys: dict[str, str] = {}
    try:
        if adapt:
            try:
                call = adapters.adapt(case)
            except adapters.Unsupported as e:
                pytest.fail(f"{cid}: UNSUPPORTED by the engine: {e}")
            except adapters.AdapterError as e:
                pytest.fail(f"{cid}: adapter cannot map inputs: {e}")
            fn, kwargs, xfail_keys = call.fn, call.kwargs, call.xfail_keys
        else:
            fn = TOOLS.get(case.get("tool"))
            if fn is None:
                pytest.fail(f"{cid}: unknown tool {case.get('tool')!r}; expected one of {sorted(TOOLS)}")
            kwargs = dict(case.get("inputs") or {})
            kwargs.setdefault("year", case.get("year"))
            if case.get("tool") in ("irpf_annual", "modelo_303"):   # fixture rules are fake `vc` rules; the region is explicit, never defaulted
                kwargs.setdefault("region", "vc")
        out = fn(**kwargs)
    except rules.RuleError as e:
        pytest.fail(f"{cid}: rule data missing/unusable for year {case.get('year')}: {e}")
    except TypeError as e:
        pytest.fail(f"{cid}: inputs do not match {case['tool']} signature: {e}")
    problems = _compare(case, out["result"], xfail_keys)
    if problems:
        pytest.fail(f"{cid} [{(case.get('source') or {}).get('doc')}]: " + "; ".join(problems))
    if xfail_keys:   # everything checkable passed; the rest cannot be checked with the available rules
        pytest.xfail(f"{cid}: " + "; ".join(f"{k}: {r}" for k, r in xfail_keys.items()))


def test_loader_self_test_on_fixture_case(monkeypatch):
    monkeypatch.setenv("AUTONOMO_TAX_RULES_DIR", str(FIX_RULES))
    rules.clear_cache()
    cases = load_cases(HERE / "fixtures" / "golden_example.yaml")
    assert cases
    for c in cases:
        run_case(c)


def test_loader_reports_missing_rule_data_clearly(monkeypatch):
    monkeypatch.setenv("AUTONOMO_TAX_RULES_DIR", str(FIX_RULES))
    rules.clear_cache()
    with pytest.raises(pytest.fail.Exception, match="rule data missing"):
        run_case({"id": "x", "tool": "modelo_130", "year": 1999,
                  "inputs": {"quarter": 1, "cumulative_income": 1, "cumulative_expenses": 0}, "expected": {}})


GOLDEN = sorted((HERE / "golden" / "cases").rglob("*.yaml"))


@pytest.mark.real_rules
@pytest.mark.parametrize("path", GOLDEN, ids=[str(p.relative_to(HERE / "golden" / "cases")) for p in GOLDEN])
def test_golden_case(path):
    for case in load_cases(path):
        run_case(case, adapt=True)
