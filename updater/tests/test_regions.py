"""Offline tests for the regional-norm watcher (tracked.yaml `regional_norms`).

Recorded real responses (tests/fixtures) exist for two regions: ct (BOE-A-2024-6951, Codigo tributario de Cataluna) and
md (BOCM-m-2010-90068, a non-BOE prefix served by the BOE consolidated API). Tests use `--regions ct,md` so that no other
regional request is made (a missing fixture shows up in transport.misses).
"""
import json
import re
from pathlib import Path

import pytest
import yaml

import monitor
from test_extensions import check_schema
from test_monitor import ARGS, FIX, TODAY

ROOT = monitor.ROOT
REGIONS = ["--regions", "ct,md"]


def run(tmp_path, tag, regions=REGIONS, fixtures=FIX, state=None, until=None):
    transport = monitor.FixtureTransport(fixtures)
    http = monitor.Http(transport=transport, min_interval=0, sleep=lambda s: None)
    out = tmp_path / f"out_{tag}"
    args = list(ARGS)
    i = args.index("--regions")
    args[i + 1:i + 2] = regions[1:]
    code = monitor.main(args + ["--state", str(state or tmp_path / "state.json"), "--out", str(out),
                                "--rules-dir", str(tmp_path / "no_rules")], http=http)
    md = sorted(out.glob("*.md"))[-1]
    return code, md.read_text(encoding="utf-8"), json.loads(md.with_suffix(".json").read_text(encoding="utf-8")), transport


def rows(data):
    return {r["region"]: r for r in data["regions"]}


@pytest.fixture(scope="module")
def existing_state_replay(tmp_path_factory):
    """State written by a run that does not know the regional norms (`--regions none`), then runs with ct,md."""
    tmp = tmp_path_factory.mktemp("regions")
    base = run(tmp, "base", regions=["--regions", "none"])
    st0 = json.loads((tmp / "state.json").read_text(encoding="utf-8"))
    first = run(tmp, "first")
    second = run(tmp, "second")
    return base, st0, first, second, tmp


def test_existing_state_has_no_regional_entries_before(existing_state_replay):
    (code, _, data, _), st0, *_ = existing_state_replay
    assert code == 10 and not [k for k in st0["norms"] if k.startswith("REG_")]
    assert rows(data)["ct"]["status"] == "not_checked" and rows(data)["vc"]["status"] in ("unchanged", "amended", "updated")


def test_first_regional_run_baselines_silently(existing_state_replay):
    _, _, (code, md, data, transport), _, tmp = existing_state_replay
    assert transport.misses == [] and data["errors"] == []
    # nothing from the regions is reported as new: no historic amendments, no consolidated-text update
    assert code == monitor.EXIT_OK
    assert data["amendments"] == [] and data["norm_updates"] == [] and data["changed_norms"] == []
    assert not any(c.get("region") for c in data["changed_norms"])
    r = rows(data)
    assert r["ct"]["status"] == "baseline" and r["md"]["status"] == "baseline"
    assert r["ct"]["fecha_actualizacion"].startswith("20261119") and r["md"]["fecha_actualizacion"].startswith("20260831")
    assert "## Регионы" in md and "базовая линия записана" in md and "Новых изменений по регионам нет" in md
    # ... but the current state of both norms is recorded for the next run
    st = json.loads((tmp / "state.json").read_text(encoding="utf-8"))
    assert st["norms"]["REG_CT"]["fecha_actualizacion"].startswith("20261119") and "BOE-A-2025-16833" in st["norms"]["REG_CT"]["known"]
    assert "BOCM-m-2025-90169" in st["norms"]["REG_MD"]["known"] and len(st["norms"]["REG_MD"]["known"]) > 20


def test_second_regional_run_is_idempotent(existing_state_replay):
    *_, (code, md, data, transport), _ = existing_state_replay
    assert code == monitor.EXIT_OK and transport.misses == [] and data["errors"] == []
    assert data["amendments"] == [] and data["norm_updates"] == [] and data["affected_params"] == []
    assert rows(data)["ct"]["status"] == "unchanged" and rows(data)["md"]["status"] == "unchanged"
    assert "Новых изменений по регионам нет" in md


def test_empty_state_also_baselines_regions_silently(tmp_path):
    code, md, data, transport = run(tmp_path, "empty", regions=["--regions", "ct"])
    assert transport.misses == [] and data["errors"] == []
    assert [a for a in data["amendments"] if a.get("region")] == [] and [u for u in data["norm_updates"] if u.get("region")] == []
    assert rows(data)["ct"]["status"] == "baseline"


def test_new_regional_change_is_reported_with_region_params(existing_state_replay, tmp_path):
    *_, tmp = existing_state_replay
    state = tmp_path / "state.json"
    st = json.loads((tmp / "state.json").read_text(encoding="utf-8"))
    # simulate "we saw this norm before the latest amendment": older fecha_actualizacion and one amending id unknown
    st["norms"]["REG_MD"]["fecha_actualizacion"] = "20260101T000000Z"
    st["norms"]["REG_MD"]["known"].remove("BOCM-m-2025-90169")
    state.write_text(json.dumps(st), encoding="utf-8")
    code, md, data, transport = run(tmp_path, "new", state=state)
    assert code == monitor.EXIT_CHANGES and transport.misses == [] and data["errors"] == []
    am = [a for a in data["amendments"] if a["region"] == "md"]
    assert [a["id"] for a in am] == ["BOCM-m-2025-90169"]
    assert {"irpf.md.general_scale", "irpf.md.deductions", "irpf.md.min_taxpayer"} <= set(am[0]["params"])
    ch = [c for c in data["changed_norms"] if c["region"] == "md"]
    assert len(ch) == 1 and ch[0]["boe_id"] == "BOCM-m-2010-90068" and ch[0]["amending_id"] == "BOCM-m-2025-90169"
    assert {"irpf.md.general_scale", "irpf.md.savings_scale"} <= set(data["affected_params"])
    assert all(p.startswith("irpf.md.") or not p.startswith("irpf.") or p.startswith("irpf.vc.") for p in data["affected_params"])
    r = rows(data)
    assert r["md"]["status"] == "amended" and r["md"]["amendments"] == ["BOCM-m-2025-90169"] and r["ct"]["status"] == "unchanged"
    assert "## Регионы" in md and "BOCM-m-2025-90169" in md and "НОВЫЕ изменяющие нормы" in md
    assert md.index("## Регионы") < md.index("BOCM-m-2025-90169") < md.index("## Что проверить")
    assert "`irpf.md.general_scale`" in md
    check_schema(data)
    assert data["schema_version"] == 2
    # the state moved on: the same run again reports nothing
    code2, _, data2, _ = run(tmp_path, "new2", state=state)
    assert code2 == monitor.EXIT_OK and data2["amendments"] == [] and data2["affected_params"] == []


def test_consolidated_text_update_without_new_amendment(existing_state_replay, tmp_path):
    *_, tmp = existing_state_replay
    state = tmp_path / "state.json"
    st = json.loads((tmp / "state.json").read_text(encoding="utf-8"))
    st["norms"]["REG_CT"]["fecha_actualizacion"] = "20260101T000000Z"
    state.write_text(json.dumps(st), encoding="utf-8")
    code, md, data, _ = run(tmp_path, "upd", state=state)
    assert code == monitor.EXIT_CHANGES and rows(data)["ct"]["status"] == "updated"
    ch = [c for c in data["changed_norms"] if c["region"] == "ct"]
    assert len(ch) == 1 and ch[0]["amending_id"] is None and "irpf.ct.general_scale" in ch[0]["params"]
    assert "Обновлены консолидированные тексты (регионы)" in md


def test_unresolvable_regional_id_is_an_error_and_not_baselined(tmp_path):
    empty = tmp_path / "empty_fixtures"
    empty.mkdir()
    code, md, data, transport = run(tmp_path, "err", regions=["--regions", "ct"], fixtures=empty)
    assert code == monitor.EXIT_INCOMPLETE and any("REG_CT" in e for e in data["errors"])
    assert rows(data)["ct"]["status"] == "error"
    assert "REG_CT" not in json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))["norms"]


def test_unknown_region_code_is_a_usage_error(tmp_path):
    assert monitor.main(["--regions", "xx", "--state", str(tmp_path / "s.json"), "--out", str(tmp_path / "o")]) == 2


# ------------------------------------------------------------------ configuration
CODES = "an ar as ib cn cb cl cm ct ex ga md mc ri vc".split()


def test_tracked_regional_norms_cover_all_15_regions():
    cfg = monitor.load_tracked(monitor.HERE / "tracked.yaml")
    assert sorted(cfg["_regions"]) == sorted(CODES)
    assert "norms" in cfg and "regional_norms" in cfg  # separate keys
    # vc is the already tracked Ley 13/1997 (not watched twice), the other 14 get their own state key
    assert cfg["_regions"]["vc"]["keys"] == ["VC_L13_1997"] and "REG_VC" not in cfg["_regional"]
    assert {n["region"] for n in cfg["_regional"].values()} == {c for c in CODES if c != "vc"}
    ids = [n["id"] for n in cfg["_regional"].values()]
    assert len(ids) == len(set(ids)) and "BOE-A-2025-16833" in ids  # Ley 8/2025 Cataluña art. 61: IRPF rural-rent deduction
    for code in CODES:  # every region maps to the 7 standard irpf.<code>.* params
        mapped = {p for p, n, k, o in cfg["_refs"] if n in cfg["_regions"][code]["keys"] and p.startswith(f"irpf.{code}.")}
        assert {f"irpf.{code}.{s}" for s in cfg["regional_param_suffixes"]} <= mapped


def test_regions_yaml_boe_ids_match_tracked():
    cfg = monitor.load_tracked(monitor.HERE / "tracked.yaml")
    regs = yaml.safe_load((ROOT / "data" / "rules" / "regions.yaml").read_text(encoding="utf-8"))["regions"]
    assert sorted(regs) == sorted(CODES)
    tracked: dict[str, set] = {}
    for r in cfg["regional_norms"]:
        tracked.setdefault(r["region"], set()).add(r["id"])
    for code, r in regs.items():  # the main regional tax law must be among the tracked norms of that region
        assert r["boe_id"] in tracked[code], code


def test_rules_params_are_linked_to_region_norms():
    cfg = monitor.load_tracked(monitor.HERE / "tracked.yaml")
    added = monitor.add_rules_refs(cfg, ROOT / "data" / "rules")
    assert added > 0
    assert any(p == "irpf.ct.deductions" and n == "REG_CT" for p, n, k, o in cfg["_refs"])
