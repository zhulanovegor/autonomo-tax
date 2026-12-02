import asyncio
import json

import pytest
from mcp.client import Client

from autonomo_tax import api
from autonomo_tax.profile import load_profile
from autonomo_tax.server import mcp

EXPECTED = {"irpf_annual", "modelo_130", "modelo_303", "reta_cuota", "reta_regularizacion", "cash_plan",
            "check_expense", "search_kb", "get_rule", "deadlines", "whats_new"}


def _payload(res):
    if getattr(res, "structured_content", None):
        sc = res.structured_content
        return sc.get("result", sc) if set(sc) == {"result"} and isinstance(sc["result"], dict) and "breakdown" in sc["result"] else sc
    return json.loads(res.content[0].text)


async def _run(name, args):
    async with Client(mcp) as c:
        return await c.call_tool(name, args)


def test_server_lists_exactly_the_contract_tools():
    async def go():
        async with Client(mcp) as c:
            return await c.list_tools()

    tools = asyncio.run(go()).tools
    assert {t.name for t in tools} == EXPECTED
    assert all(t.description and len(t.description) < 700 for t in tools)


def test_tool_call_returns_json_with_sources():
    out = _payload(asyncio.run(_run("modelo_130", {"year": 2025, "quarter": 2, "cumulative_income": 20000,
                                                    "cumulative_expenses": 8000, "prior_payments": 1000})))
    assert out["result"]["payment"] == 1280
    assert out["sources"] and out["breakdown"]


def test_tool_error_is_reported_not_raised():
    out = _payload(asyncio.run(_run("get_rule", {"param_id": "nope.nope", "year": 2025})))
    assert out["error"]["type"] == "RuleNotFound"


def test_irpf_tool_through_mcp_with_profile_override():
    out = _payload(asyncio.run(_run("irpf_annual", {
        "year": 2025, "profile": {"region": "vc", "family": {"married": True, "spouse_income": 0}},
        "incomes": 40000, "expenses": [{"amount": 8000}, {"amount": 3000, "kind": "reta"}]})))
    assert out["result"]["cheaper"] == "joint"


def test_profile_loaded_from_disk_and_overridden(tmp_path, monkeypatch):
    f = tmp_path / "p.yaml"
    f.write_text("region: vc\nfamily: {married: true, spouse_income: 0}\nbirth_year: 1990\n")
    monkeypatch.setenv("AUTONOMO_TAX_PROFILE", str(f))
    p = load_profile({"family": {"spouse_income": 100}})
    assert p["family"] == {"married": True, "spouse_income": 100} and p["birth_year"] == 1990
    out = api.irpf_annual(2025, None, 40000, [])
    assert out["result"]["joint"] is not None


def test_get_rule_and_unverified_flag():
    assert api.get_rule("iva.rates", 2025)["result"]["value"]["general"] == 0.21
    with pytest.raises(Exception):
        api.get_rule("activity.test_announced", 2025)
    assert api.get_rule("activity.test_announced", 2025, allow_unverified=True)["warnings"]


def test_deadlines_sorted_and_filtered():
    out = api.deadlines("2025-04-10")
    rows = out["result"]["deadlines"]
    assert [r["to"] for r in rows] == sorted(r["to"] for r in rows)
    assert all(r["to"] >= "2025-04-10" for r in rows)
    assert rows[0]["days_left"] == 10 and rows[0]["form"] in {"130", "303"}
    assert any(r["to"].startswith("2026") for r in rows)


def test_whats_new_lists_pending_and_recent():
    out = api.whats_new("2026-12-01")["result"]
    ids = {(r["id"], r["year"]) for r in out["pending_or_unverified"]}
    assert ("activity.m130.rate", 2027) in ids and ("activity.test_announced", 2025) in ids
    assert out["new_or_changed"]
    assert not api.whats_new("2030-01-01")["result"]["new_or_changed"]
