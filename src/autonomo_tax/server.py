"""MCP stdio server `autonomo-tax`. Thin wrappers over api.py; every tool returns JSON {result, breakdown, sources, warnings}."""
from __future__ import annotations

import functools
from typing import Any

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server  # type: ignore

from . import api, rules

mcp = _Server(
    "autonomo-tax",
    instructions=(
        "Spanish autonomo tax engine (EDS, IVA general, the 15 common-regime regions; not Pais Vasco/Navarra/Ceuta/Melilla). The region comes from the profile (`region:`) or the `region` argument: there is no default, ask the user if it is missing. All numbers come from sourced rule files; "
        "each answer lists sources (url, article, quote) and warnings. Not tax advice; verify with a gestor."
    ),
)


def _safe(fn):
    @functools.wraps(fn)
    def wrapper(*a, **kw):
        try:
            return fn(*a, **kw)
        except rules.RuleError as e:
            return {"error": {"type": type(e).__name__, "message": str(e)}, "result": None, "breakdown": [], "sources": [], "warnings": []}
        except (ValueError, KeyError, TypeError) as e:
            return {"error": {"type": type(e).__name__, "message": f"invalid input or rule shape: {e!r}"},
                    "result": None, "breakdown": [], "sources": [], "warnings": []}

    return wrapper


def _tool(description: str):
    def deco(fn):
        mcp.tool(description=description)(_safe(fn))
        return fn

    return deco


@_tool("Annual IRPF for an autonomo in EDS: incomes, expenses (list of {amount, kind: general|reta|home_supplies|health_insurance, deductible_pct}) "
       "-> net income, reductions (art. 32.2/32.3 via options), state+regional scales, minimos, joint vs individual, cuota diferencial. "
       "use_fallback=true uses fallback_value of pending_convalidation rules. "
       "options: start_reduction, reduction_32_2, pagos_fraccionados, withholdings, savings_income, regional_deductions[{id,amount}]. "
       "profile (family, birth_year) comes from ~/.config/autonomo-tax/profile.yaml, overridable per call. "
       "region (an ar as ib cn cb cl cm ct ex ga md mc ri vc; 'state_only' = state part only) is required, from profile or argument.")
def irpf_annual(year: int, profile: dict | None = None, incomes: Any = None, expenses: Any = None,
                options: dict | None = None, allow_unverified: bool = False, use_fallback: bool = False,
                region: str | None = None) -> dict:
    return api.irpf_annual(year, profile, incomes, expenses, options, allow_unverified, use_fallback, region)


@_tool("Modelo 130 payment for a quarter from year-to-date cumulative income and expenses (expenses include RETA). "
       "Applies the rate, difficult-expense deduction, prior payments, withholdings and optional art. 110.3.c deduction (prior_year_net). Never negative; reports carry_forward.")
def modelo_130(year: int, quarter: int, cumulative_income: float, cumulative_expenses: float, prior_payments: float = 0.0,
               withholdings: float = 0.0, prior_year_net: float | None = None, exempt_70pct_withholding: bool = False,
               profile: dict | None = None, allow_unverified: bool = False, use_fallback: bool = False) -> dict:
    return api.modelo_130(year, quarter, cumulative_income, cumulative_expenses, prior_payments, withholdings,
                          prior_year_net, exempt_70pct_withholding, profile, allow_unverified, use_fallback)


@_tool("Modelo 303 for a quarter. sales: [{base, rate: general|reduced|super_reduced|decimal, kind: domestic|eu_b2b|non_eu_b2b|export}]; "
       "purchases: [{base, rate, vat?, deductible_pct?, kind: domestic|eu_reverse_charge}]. B2B services to businesses abroad are not subject (art. 69) "
       "but input VAT stays deductible (art. 94.Uno.2): result may be negative (compensar/devolver). "
       "Refuses for region cn (Canarias: IGIC, Modelo 420). Region from profile or `region` argument (required).")
def modelo_303(year: int, quarter: int, sales: list[dict] | None = None, purchases: list[dict] | None = None,
               carry_in: float = 0.0, profile: dict | None = None, allow_unverified: bool = False,
               region: str | None = None) -> dict:
    return api.modelo_303(year, quarter, sales, purchases, carry_in, profile, allow_unverified, region=region)


@_tool("Monthly RETA cuota from net monthly income (ingresos - gastos, before RETA). Applies the generic deduction, bracket, base (minimum by default) and total rate; "
       "tarifa_plana defaults to the profile's tarifa_plana.from.")
def reta_cuota(year: int, net_monthly: float, tarifa_plana: bool | None = None, chosen_base: float | None = None,
               plana_month: int | None = None, plana_extension: bool = False, profile: dict | None = None,
               allow_unverified: bool = False) -> dict:
    return api.reta_cuota(year, net_monthly, tarifa_plana, chosen_base, plana_month, plana_extension, profile, allow_unverified)


@_tool("RETA annual regularizacion: compares the declared monthly base(s) with the bracket of the real average net income; returns amount owed or refund.")
def reta_regularizacion(year: int, months: int, declared_base: float | list[float], real_net_annual: float,
                        profile: dict | None = None, allow_unverified: bool = False) -> dict:
    return api.reta_regularizacion(year, months, declared_base, real_net_annual, profile, allow_unverified)


@_tool("What to set aside per month and quarter: modelo 130, modelo 303, RETA and expected Renta balance. "
       "monthly_income / monthly_expenses: number (applied to active months) or list of 12 (expenses net of VAT, excluding RETA). Clients come from the profile. "
       "Region from profile or `region` (required); for cn (Canarias) IVA/303 is skipped with a warning (IGIC).")
def cash_plan(year: int, profile: dict | None = None, monthly_income: Any = 0.0, monthly_expenses: Any = 0.0,
              options: dict | None = None, allow_unverified: bool = False, use_fallback: bool = False,
              region: str | None = None) -> dict:
    return api.cash_plan(year, profile, monthly_income, monthly_expenses, options, allow_unverified, use_fallback, region)


@_tool("Look up an expense in the knowledge base: verdict (yes/partial/no/depends), share, conditions, documents, pitfalls, law and DGT citations. Accepts Spanish, Russian or English text.")
def check_expense(text: str) -> dict:
    return api.check_expense(text)


@_tool("Ranked keyword search over the knowledge base (deductions and topic notes); accent-insensitive, ES/RU/EN synonyms.")
def search_kb(query: str, limit: int = 8) -> dict:
    return api.search_kb(query, limit)


@_tool("Return one rule parameter for a year with value, status, effective dates and primary source (url, article, quote).")
def get_rule(param_id: str, year: int, region: str | None = None, allow_unverified: bool = False) -> dict:
    return api.get_rule(param_id, year, region, allow_unverified)


@_tool("Upcoming tax deadlines (130, 303, 390, 100, 720/721, census options) from the calendar rules, from from_date (default today).")
def deadlines(from_date: str | None = None, limit: int = 20) -> dict:
    return api.deadlines(from_date, limit)


@_tool("Rule parameters added or re-verified since a date, plus every parameter still pending convalidation, announced or unknown.")
def whats_new(since: str | None = None) -> dict:
    return api.whats_new(since)


def main() -> None:
    mcp.run("stdio")


if __name__ == "__main__":
    main()
