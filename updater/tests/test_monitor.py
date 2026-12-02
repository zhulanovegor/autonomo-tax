"""Offline tests: all HTTP is served from recorded real responses in tests/fixtures/.

Fixtures were recorded with:
  uv run --project . python updater/monitor.py --since 2026-11-20 --until 2026-11-30 \
      --state /tmp/s.json --out /tmp/r --record-fixtures updater/tests/fixtures --today 2026-12-02
"""
import datetime as dt
import json
import re
from pathlib import Path

import httpx
import pytest

import monitor

FIX = Path(__file__).parent / "fixtures"
TODAY = "2026-12-02"
# regional norms are covered by tests/test_regions.py (2 recorded regions); the base replay stays on the state norms only
ARGS = ["--since", "2026-11-20", "--until", "2026-11-30", "--today", TODAY, "--regions", "none"]


def run_cli(tmp_path, tag="a", extra=()):
    transport = monitor.FixtureTransport(FIX)
    http = monitor.Http(transport=transport, min_interval=0, sleep=lambda s: None)
    out = tmp_path / f"reports_{tag}"
    code = monitor.main(ARGS + ["--state", str(tmp_path / "state.json"), "--out", str(out),
                                "--rules-dir", str(tmp_path / "no_rules"), *extra], http=http)
    md = sorted(out.glob("*.md"))[-1]
    return code, md.read_text(encoding="utf-8"), json.loads(md.with_suffix(".json").read_text(encoding="utf-8")), transport


@pytest.fixture(scope="module")
def replay(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("replay")
    first = run_cli(tmp, "first")
    second = run_cli(tmp, "second")
    return first, second, tmp


# ---------------------------------------------------------------- acceptance
def test_replay_detects_rdl_43_2026_as_lirpf_amendment(replay):
    (code, md, data, transport), _, _ = replay
    assert code == monitor.EXIT_CHANGES == 10
    assert transport.misses == []
    am = [a for a in data["amendments"] if a["id"] == "BOE-A-2026-24701" and a["norm"] == "LIRPF"]
    assert len(am) == 1
    a = am[0]
    assert a["numero"] == "43/2026" and a["fecha_publicacion"] == "2026-11-25"
    assert "disposición adicional 67" in a["texto"] and "art. 101.11" in a["texto"]
    assert {"art:101", "da:67", "dt:32"} <= set(a["keys"])
    assert {"activity.m130.rate", "activity.eds.difficult_expenses_pct"} <= set(a["params"])
    # the human report (Russian) lists it with a link and the param ids
    assert "Что изменилось" in md and "Что проверить в data/rules" in md and "Статус RDL" in md
    assert "https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-24701" in md
    assert "Real Decreto-ley 43/2026" in md and "`activity.m130.rate`" in md


def test_second_run_with_same_state_reports_nothing_new(replay):
    _, (code, md, data, transport), _ = replay
    assert code == monitor.EXIT_OK == 0
    assert transport.misses == []
    assert not data["amendments"] and not data["norm_updates"] and not data["journal_hits"]
    assert not data["rdl_events"] and not data["dgt_new"] and not data["errors"]
    assert "Нет новых" in md


def test_pending_rdl_tracker_and_convalidations(replay):
    (_, _, data, _), _, tmp = replay
    st = {r["key"]: r for r in data["rdl_status"]}
    assert st["43/2026"]["status"] == "pending" and st["43/2026"]["deadline"] == "2027-01-05"
    assert st["43/2026"]["promulgacion"] == "2026-11-24"
    assert set(st["43/2026"]["norms"]) >= {"LIRPF", "RIRPF", "LIVA", "RIVA"}
    # convalidated by Congreso resolutions found in the journal
    assert st["38/2026"]["status"] == "convalidated" and st["38/2026"]["resolution_id"] == "BOE-A-2026-25021"
    assert st["33/2026"]["status"] == "convalidated" and st["33/2026"]["resolved_on"] == "2026-11-20"
    # back-filled from before --since: RDL 29/2026 was convalidated on 2026-11-13
    assert st["29/2026"]["status"] == "convalidated" and st["29/2026"]["resolved_on"] == "2026-11-13"


def test_no_boe_days_are_handled(replay):
    (_, _, data, _), _, _ = replay
    assert "2026-11-22" in data["days_no_boe"] and "2026-11-29" in data["days_no_boe"]  # Sundays: 404
    assert data["errors"] == []


def test_journal_flags_rdl_and_skips_convalidation_resolutions(replay):
    (_, _, data, _), _, _ = replay
    ids = {h["id"]: h for h in data["journal_hits"]}
    assert ids["BOE-A-2026-24701"]["priority"] == "высокий"
    assert "autonomos" in ids["BOE-A-2026-24701"]["matches"]
    assert not any("convalidaci" in h["title"].lower() for h in data["journal_hits"])


def test_dgt_is_best_effort_and_informational(replay):
    (_, _, data, _), _, _ = replay
    assert data["dgt_new"] and all(d["id"].startswith("V") for d in data["dgt_new"])


def test_state_file_is_written_and_rules_untouched(replay):
    _, _, tmp = replay
    st = json.loads((tmp / "state.json").read_text())
    assert "BOE-A-2026-24701" in st["norms"]["LIRPF"]["known"]
    assert "20261125" in st["journal"]["done_dates"]


def test_monitor_never_modifies_rules_dir(tmp_path):
    rules = tmp_path / "rules" / "2026"
    rules.mkdir(parents=True)
    f = rules / "activity.yaml"
    f.write_text("year: 2026\narea: activity\nparams:\n  activity.m130.rate:\n    value: 0.2\n"
                 "    source: {boe_id: BOE-A-2006-20764, article: 'art. 101.11', url: x, quote: y}\n")
    before = f.read_bytes()
    transport = monitor.FixtureTransport(FIX)
    http = monitor.Http(transport=transport, min_interval=0, sleep=lambda s: None)
    code = monitor.main(ARGS + ["--state", str(tmp_path / "s.json"), "--out", str(tmp_path / "o"),
                                "--rules-dir", str(rules.parent), "--no-dgt"], http=http)
    assert code == 10 and f.read_bytes() == before
    assert (tmp_path / "o").exists()
    # the real rules file is picked up as an additional origin for the param
    data = json.loads(sorted((tmp_path / "o").glob("*.json"))[0].read_text())
    origins = {o for r in data["review_params"] if r["param"] == "activity.m130.rate" for o in r["origins"]}
    assert any("activity.yaml" in o for o in origins)


# ---------------------------------------------------------------- unit tests
def test_article_keys_from_boe_texts():
    t = ("la disposición derogatoria 2.3 y SE MODIFICA, con los efectos indicados, los arts. 30.2, 96.2.b) y 100.4 "
         "y la disposición adicional 13.1 por Ley 16/2013, de 29 de octubre")
    assert monitor.article_keys(t) == {"dd:2", "art:30", "art:96", "art:100", "da:13"}
    t = ", con los efectos indicados, el art. 101.11 y la disposición transitoria 32 y SE AÑADE, con efectos desde el 1 de enero de 2026, la disposición adicional 67, por Real Decreto-ley 43/2026, de 24 de noviembre"
    assert monitor.article_keys(t) == {"art:101", "dt:32", "da:67"}
    t = "SE AÑADE el art. 163 novovicies y modifica las disposiciones adicionales 50, 58, por Real Decreto-ley 7/2026"
    assert monitor.article_keys(t) == {"art:163novovicies", "da:50", "da:58"}
    assert monitor.article_keys("SE CORRIGEN errores en el Real Decreto-ley 6/2026, de 3 de marzo") == set()


def test_effects_parsing():
    assert monitor.effects_from_text("con efectos desde el 1 de enero de 2027, la disposición adicional 61") == "с 1 de enero de 2027"
    assert "см. текст" in monitor.effects_from_text("con los efectos indicados, el art. 1")
    assert monitor.effects_from_text("el art. 36") == ""


def test_business_days_deadline():
    assert monitor.add_business_days(dt.date(2026, 11, 24), 30) == dt.date(2027, 1, 5)
    assert monitor.add_business_days(dt.date(2026, 11, 28), 1) == dt.date(2026, 11, 30)  # Sat -> Mon


def _ctx(state=None, today="2026-12-20"):
    cfg = monitor.load_tracked(monitor.HERE / "tracked.yaml")
    return monitor.Ctx(http=None, cfg=cfg, state=state or monitor.empty_state(), since=dt.date(2026, 11, 1),
                       until=dt.date(2026, 11, 30), today=dt.date.fromisoformat(today))


def _rdl(key="50/2026", prom="2026-10-01", status="pending"):
    return {"key": key, "id": "BOE-A-2026-1", "titulo": "x", "promulgacion": prom, "publicacion": prom,
            "deadline": monitor.add_business_days(dt.date.fromisoformat(prom), 30).isoformat(), "status": status,
            "norms": ["LIRPF"], "resolution_id": None, "resolved_on": None, "boe_derogacion": "N", "url": "u"}


def test_rdl_overdue_when_window_covered_and_no_convalidation():
    ctx = _ctx()
    ctx.state["rdls"]["50/2026"] = _rdl()
    monitor.evaluate_rdl_windows(ctx, dt.date(2026, 9, 25))
    assert ctx.state["rdls"]["50/2026"]["status"] == "overdue"
    assert [e["event"] for e in ctx.rdl_events] == ["overdue"]
    monitor.evaluate_rdl_windows(ctx, dt.date(2026, 9, 25))  # flagged only once
    assert len(ctx.rdl_events) == 1


def test_rdl_unverified_when_window_not_covered():
    ctx = _ctx()
    ctx.state["rdls"]["50/2026"] = _rdl()
    monitor.evaluate_rdl_windows(ctx, dt.date(2026, 11, 20))
    assert ctx.state["rdls"]["50/2026"]["status"] == "unverified" and not ctx.rdl_events


def test_not_yet_due_stays_pending_and_derogation_is_mapped():
    ctx = _ctx(today="2026-10-15")
    ctx.state["rdls"]["50/2026"] = _rdl()
    monitor.evaluate_rdl_windows(ctx, dt.date(2026, 9, 25))
    assert ctx.state["rdls"]["50/2026"]["status"] == "pending"
    monitor.apply_convalidation(ctx, "50/2026", {"status": "derogated", "resolution_id": "BOE-A-2026-2", "published": "2026-10-10"})
    assert ctx.state["rdls"]["50/2026"]["status"] == "derogated"
    assert ctx.rdl_events[0]["event"] == "derogated"


def test_convalidation_title_mapping(tmp_path):
    ctx = _ctx()
    sumario = {"data": {"sumario": {"diario": [{"seccion": [{"codigo": "3", "nombre": "III. Otras disposiciones", "departamento": [
        {"nombre": "CORTES GENERALES", "epigrafe": {"nombre": "Medidas urgentes", "item": [
            {"identificador": "BOE-A-2026-9", "titulo": "Resolución de 1 de diciembre de 2026, del Congreso de los Diputados, por la que se ordena la publicación del Acuerdo de derogación del Real Decreto-ley 50/2026, de 1 de octubre"}]}}]}]}]}}}

    class H:
        def get(self, url, accept=None):
            return monitor.Resp(200, json.dumps(sumario), url)

    ctx.http = H()
    assert monitor.scan_day(ctx, dt.date(2026, 12, 2), monitor.compile_keywords(ctx.cfg), flag=True)
    assert ctx.state["convalidations"]["50/2026"]["status"] == "derogated"
    assert ctx.journal_hits == []


def test_http_retries_5xx_and_gives_up_politely():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(503) if len(calls) < 3 else httpx.Response(200, text="ok")

    sleeps = []
    h = monitor.Http(transport=httpx.MockTransport(handler), min_interval=0, sleep=sleeps.append, backoff=1)
    assert h.get("https://example.test/x").text == "ok" and len(calls) == 3 and sleeps == [1, 2]
    bad = monitor.Http(transport=httpx.MockTransport(lambda r: httpx.Response(500)), min_interval=0, sleep=lambda s: None, retries=2)
    with pytest.raises(monitor.FetchError):
        bad.get("https://example.test/y")


def test_404_is_not_retried_and_rate_limit_sleeps():
    calls = []
    h = monitor.Http(transport=httpx.MockTransport(lambda r: calls.append(1) or httpx.Response(404, text="x")),
                     min_interval=0.5, sleep=lambda s: sleeps.append(s))
    sleeps = []
    assert h.get("https://example.test/a").status_code == 404
    h.get("https://example.test/b")
    assert len(calls) == 2 and sleeps and 0 < sleeps[0] <= 0.5  # <= 2 requests/second


def test_petete_parser():
    html = ('<script>updateNumResults("2", "13");</script><table><tr><td id="doc_1" onClick="x">'
            '<h4><span class="NUM-CONSULTA"><strong> V5813-26 </strong></span></h4>'
            '<span class="DESCRIPCION-HECHOS"> Hechos &aacute; </span>'
            '<span class="CUESTION-PLANTEADA"><i> Pregunta </i></span></td></tr></table>')
    total, rows = monitor.parse_petete(html)
    assert total == 13 and rows == [{"id": "V5813-26", "hechos": "Hechos á", "cuestion": "Pregunta"}]


def test_tracked_yaml_is_consistent():
    cfg = monitor.load_tracked(monitor.HERE / "tracked.yaml")
    assert {n["id"] for n in cfg["norms"].values()} >= {"BOE-A-2006-20764", "BOE-A-2007-6820", "BOE-A-1992-28740", "BOE-A-2012-14696"}
    contract = (monitor.ROOT / "docs" / "CONTRACT.md").read_text(encoding="utf-8")
    mapped = {p for p, *_ in cfg["_refs"]}
    for pid in mapped:  # every mapped param id must exist in the contract (regions: via the irpf.<code>.* template)
        m = re.match(r"irpf\.([a-z]{2})\.(\w+)$", pid)
        if m and m.group(1) != "vc" and m.group(1) in cfg["_regions"]:
            assert f"`irpf.<code>.{m.group(2)}`" in contract or f"`{m.group(2)}`" in contract, pid
        else:
            assert f"`{pid}`" in contract, pid
