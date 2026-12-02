"""Offline tests for DOGV monitoring, holiday-aware RDL deadlines and the downstream JSON schema.

DOGV fixtures: real responses of https://dogv.gva.es/dogv-portal/dogv?lang=es&date=YYYY-MM-DD recorded for
2026-07-25..2026-08-15 and 2026-11-20..2026-11-30 (tests/fixtures/get_dogv_portal_dogv_*.json.gz).
"""
import re
import datetime as dt
import json
from pathlib import Path

import pytest

import monitor
from test_monitor import FIX, replay, run_cli  # noqa: F401  (replay is a module fixture)

D = dt.date.fromisoformat


def dogv_ctx(since, until, state=None):
    transport = monitor.FixtureTransport(FIX)
    http = monitor.Http(transport=transport, min_interval=0, sleep=lambda s: None)
    cfg = monitor.load_tracked(monitor.HERE / "tracked.yaml")
    ctx = monitor.Ctx(http=http, cfg=cfg, state=state or monitor.empty_state(), since=D(since), until=D(until), today=D("2026-12-02"))
    return ctx, transport


# ------------------------------------------------------------------ DOGV
@pytest.fixture(scope="module")
def dogv_replay():
    ctx, transport = dogv_ctx("2026-07-25", "2026-08-15")
    monitor.scan_dogv(ctx)
    return ctx, transport


def test_dogv_replay_finds_ley_5_2026_gv(dogv_replay):
    ctx, transport = dogv_replay
    assert transport.misses == [] and ctx.errors == []
    by_id = {h["id"]: h for h in ctx.dogv_hits}
    h = by_id["2026/26204"]
    assert h["date"] == "2026-08-10" and h["title"].startswith("LEY 5/2026, de 31 de julio, de medidas fiscales")
    assert h["matches"] == ["medidas fiscales"] and h["priority"] == "высокий"
    assert {"irpf.vc.general_scale", "irpf.vc.savings_scale", "irpf.vc.deductions", "irpf.vc.min_taxpayer"} <= set(h["params"])
    assert all(p.startswith("irpf.vc.") for x in ctx.dogv_hits for p in x["params"])
    assert h["url"].endswith("signatura=2026/26204")
    # the budget law published the same day is flagged too
    assert by_id["2026/25581"]["matches"] == ["ley de presupuestos"]


def test_dogv_replay_has_no_budget_noise_and_handles_non_publication_days(dogv_replay):
    ctx, _ = dogv_replay
    # "ampliacion de credito ... en virtud de lo previsto en la Ley de Presupuestos" is not a budget law
    assert not any("ampliación de crédito" in h["title"] for h in ctx.dogv_hits)
    assert "2026-08-09" in ctx.days_no_dogv  # Sunday: 200 with null body
    assert len(ctx.days_dogv) + len(ctx.days_no_dogv) == 22


def test_dogv_scan_is_idempotent_with_state(dogv_replay):
    ctx, _ = dogv_replay
    ctx2, transport2 = dogv_ctx("2026-07-25", "2026-08-15", state=ctx.state)
    monitor.scan_dogv(ctx2)
    assert ctx2.dogv_hits == [] and transport2.misses == []


def test_dogv_keywords_spanish_and_valencian():
    cfg = monitor.load_tracked(monitor.HERE / "tracked.yaml")
    kw = monitor.compile_dogv_keywords(cfg)

    def labels(t):
        f = monitor.fold(t)
        return {lab for lab, rx, _ in kw if rx.search(f)}
    assert "IRPF" in labels("Orden por la que se aprueba el modelo de Impuesto sobre la Renta de las Personas Físicas")
    assert "IRPF" in labels("Ordre per la qual s'aprova l'impost sobre la renda de les persones físiques")
    assert "tramo autonomico" in labels("Corrección del tramo autonómico")
    assert "tramo autonomico" in labels("Correcció del tram autonòmic")
    assert "medidas fiscales" in labels("LLEI 5/2026, de mesures fiscals, de gestió administrativa")
    assert "ley de presupuestos" in labels("LLEI 4/2026, de 22 de juliol, de pressupostos de la Generalitat per a l'exercici 2026.")
    assert "ley de presupuestos" in labels("DECRETO LEY 2/2027, de presupuestos de la Generalitat")
    assert "ley de presupuestos" not in labels("RESOLUCIÓN por la que se autoriza una ampliación de crédito, en virtud de lo previsto en la Ley de Presupuestos")
    assert "tributos cedidos" in labels("Decreto sobre tributs cedits") and "tributos cedidos" in labels("tributos cedidos por el Estado")
    assert "deduccion" in labels("Deducción autonómica por nacimiento") and "deduccion" in labels("Deducció per naixement")
    assert not labels("RESOLUCIÓN por la que se nombra funcionario de carrera")


def test_dogv_keyword_params_exist_in_contract():
    cfg = monitor.load_tracked(monitor.HERE / "tracked.yaml")
    contract = (monitor.ROOT / "docs" / "CONTRACT.md").read_text(encoding="utf-8")
    for k in cfg["dogv_keywords"]:
        assert k["params"], k["label"]
        for p in k["params"]:
            assert p.startswith("irpf.vc.") and f"`{p}`" in contract, p


def test_dogv_in_report_and_sidecar(dogv_replay):
    ctx, _ = dogv_replay
    md = monitor.build_report(ctx, [], 10)
    assert "### DOGV (Comunitat Valenciana)" in md and "LEY 5/2026" in md and "`irpf.vc.general_scale`" in md
    side = monitor.downstream(ctx)
    ids = {h["id"] for h in side["dogv_hits"]}
    assert "2026/26204" in ids
    assert {"irpf.vc.deductions", "irpf.vc.general_scale"} <= set(side["affected_params"])


def test_dogv_http_failure_is_an_error_not_a_crash():
    import httpx
    ctx, _ = dogv_ctx("2026-08-10", "2026-08-10")
    ctx.http = monitor.Http(transport=httpx.MockTransport(lambda r: httpx.Response(503)), min_interval=0, sleep=lambda s: None, retries=1)
    monitor.scan_dogv(ctx)
    assert len(ctx.errors) == 1 and "DOGV 2026-08-10" in ctx.errors[0]
    assert ctx.state["dogv"]["done_dates"] == []  # retried next run


# ------------------------------------------------------------------ holidays
def test_holidays_file_has_sources_and_national_days_only():
    days, years = monitor.load_holidays()
    assert years == {2025, 2026, 2027}
    for d in ("2026-12-08", "2026-12-25", "2027-01-01", "2027-01-06", "2026-10-12", "2025-12-06", "2027-03-26"):
        assert D(d) in days, d
    assert D("2027-03-25") not in days  # Jueves Santo is not nationwide (17/19)
    assert D("2026-12-07") not in days  # Constitucion falls on Sunday 6 Dec: no national move
    import yaml
    doc = yaml.safe_load((monitor.HERE / "holidays.yaml").read_text(encoding="utf-8"))
    assert {y: v["boe_id"] for y, v in doc["sources"].items()} == {
        2025: "BOE-A-2024-21316", 2026: "BOE-A-2025-21667", 2027: "BOE-A-2026-21254"}


def test_business_days_with_holidays_unit():
    hol = {D("2026-12-08")}
    assert monitor.add_business_days(D("2026-12-04"), 2, hol) == D("2026-12-09")  # Mon 7, (Tue 8 skipped), Wed 9
    assert monitor.add_business_days(D("2026-12-04"), 2) == D("2026-12-08")        # legacy: holidays ignored
    assert monitor.add_business_days(D("2026-12-07"), 1, {D("2026-12-08"), D("2026-12-09")}) == D("2026-12-10")


def test_rdl_43_2026_deadline_with_holidays():
    prom = D("2026-11-24")
    # holidays inside the window: 8 Dec, 25 Dec, 1 Jan, 6 Jan  => 4 business days later than the weekday-only count
    assert monitor.add_business_days(prom, 30) == D("2027-01-05")
    assert monitor.convalidation_deadline(prom) == D("2027-01-11")


def test_replay_state_exposes_holiday_deadline(replay):
    (_, md, data, _), _, _ = replay
    st = {r["key"]: r for r in data["rdl_status"]}
    assert st["43/2026"]["deadline_holidays"] == "2027-01-11" and st["43/2026"]["deadline"] == "2027-01-05"
    assert "2027-01-11" in md and "holidays.yaml" in md


def test_overdue_uses_holiday_aware_deadline():
    cfg = monitor.load_tracked(monitor.HERE / "tracked.yaml")
    r = {"key": "43/2026", "id": "BOE-A-2026-24701", "titulo": "x", "promulgacion": "2026-11-24", "publicacion": "2026-11-25",
         "deadline": "2027-01-05", "deadline_holidays": "2027-01-11", "status": "pending", "norms": ["LIRPF"],
         "resolution_id": None, "resolved_on": None, "boe_derogacion": "N", "url": "u"}
    st = monitor.empty_state()
    st["rdls"]["43/2026"] = r
    ctx = monitor.Ctx(http=None, cfg=cfg, state=st, since=D("2026-11-25"), until=D("2027-01-08"), today=D("2027-01-08"))
    monitor.evaluate_rdl_windows(ctx, D("2026-11-25"))
    assert r["status"] == "pending" and not ctx.rdl_events  # weekday-only deadline (5 Jan) would have flagged "overdue"
    ctx.today = D("2027-01-12")
    monitor.evaluate_rdl_windows(ctx, D("2026-11-25"))
    assert r["status"] == "overdue" and ctx.rdl_events[0]["deadline"] == "2027-01-11"


# ------------------------------------------------------------------ JSON schema
TOP_KEYS = {"schema_version": int, "changed_norms": list, "boe_hits": list, "dogv_hits": list,
            "rdl_status_changes": list, "new_dgt": list, "affected_params": list}


def check_schema(data):
    for k, t in TOP_KEYS.items():
        assert isinstance(data[k], t), k
    assert data["schema_version"] == monitor.SIDECAR_SCHEMA_VERSION == 2
    for c in data["changed_norms"]:
        assert set(c) >= {"boe_id", "amending_id", "text", "params"} and isinstance(c["params"], list)
        assert re.match(r"^(BOE-A|BOA-d|BOC-j|BOCT-c|BOCL-h|BOCM-m)-\d{4}-\d+$", c["boe_id"]) and isinstance(c["text"], str)
    for h in data["boe_hits"] + data["dogv_hits"]:
        assert set(h) >= {"id", "date", "title", "matches", "params", "url"}
    for c in data["rdl_status_changes"]:
        assert set(c) >= {"rdl", "old", "new", "affected_params"} and isinstance(c["affected_params"], list)
    for d in data["new_dgt"]:
        assert set(d) == {"id", "date", "title", "url"}
    ap = data["affected_params"]
    assert ap == sorted(set(ap))
    union = {p for g in ("changed_norms", "boe_hits", "dogv_hits") for x in data[g] for p in x["params"]}
    union |= {p for c in data["rdl_status_changes"] for p in c["affected_params"]}
    assert set(ap) == union


def test_sidecar_schema_on_replay(replay):
    (_, _, data, _), (_, _, data2, _), _ = replay
    check_schema(data)
    check_schema(data2)
    c = [x for x in data["changed_norms"] if x["amending_id"] == "BOE-A-2026-24701" and x["boe_id"] == "BOE-A-2006-20764"]
    assert len(c) == 1 and "disposición adicional 67" in c[0]["text"]
    assert {"activity.m130.rate", "activity.eds.difficult_expenses_pct"} <= set(c[0]["params"])
    assert {"activity.m130.rate"} <= set(data["affected_params"])
    assert any(d["id"].startswith("V") and d["date"] is None for d in data["new_dgt"])
    # second run: nothing new anywhere
    assert data2["changed_norms"] == [] and data2["dogv_hits"] == [] and data2["affected_params"] == []


def test_rdl_status_changes_schema():
    ctx, _ = dogv_ctx("2026-11-20", "2026-11-30")
    ctx.state["rdls"]["43/2026"] = {"key": "43/2026", "id": "BOE-A-2026-24701", "titulo": "x", "promulgacion": "2026-11-24",
                                   "publicacion": "2026-11-25", "deadline": "2027-01-05", "deadline_holidays": "2027-01-11",
                                   "status": "pending", "norms": ["LIRPF"], "params": ["activity.m130.rate"],
                                   "resolution_id": None, "resolved_on": None, "boe_derogacion": "N", "url": "u"}
    monitor.apply_convalidation(ctx, "43/2026", {"status": "convalidated", "resolution_id": "BOE-A-2027-1", "published": "2027-01-10"})
    side = monitor.downstream(ctx)
    assert side["rdl_status_changes"] == [{"rdl": "43/2026", "old": "pending", "new": "convalidated",
                                           "affected_params": ["activity.m130.rate"], "deadline": "2027-01-11",
                                           "resolution_id": "BOE-A-2027-1", "published": "2027-01-10", "url": "u"}]
    check_schema(side)
