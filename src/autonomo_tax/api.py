"""Tool-level API (what the MCP server exposes). Plain Python, returns JSON-able dicts
{result, breakdown, sources, warnings}. Profile = ~/.config/autonomo-tax/profile.yaml deep-merged with per-call overrides."""
from __future__ import annotations

import datetime as dt
from typing import Any

from . import kb, regions, rules
from .calc import cash_plan as _cash
from .calc import irpf as _irpf
from .calc import m130 as _m130
from .calc import m303 as _m303
from .calc import reta as _reta
from .calc.common import source_of
from .profile import as_date, load_profile


def _region(profile: dict, region: str | None, allow_state_only: bool = True, required: bool = True) -> str | None:
    """Region from the call or the profile. There is no default: missing -> RegionError asking for it."""
    r = region or profile.get("region")
    if r is None and not required:
        return None
    return regions.resolve(r, allow_state_only=allow_state_only)


def irpf_annual(year: int, profile: dict | None = None, incomes: Any = None, expenses: Any = None,
                options: dict | None = None, allow_unverified: bool = False, use_fallback: bool = False,
                region: str | None = None) -> dict:
    """use_fallback=True: use `fallback_value` of pending_convalidation params. region overrides profile.region ('state_only' = state part only)."""
    p = load_profile(profile)
    return _irpf.irpf_annual(year, p, incomes, expenses, options=options, region=_region(p, region),
                             allow_unverified=allow_unverified, use_fallback=use_fallback)


def minimo_personal_familiar(year: int, region: str | None = None, **kw) -> dict:
    """Mínimo personal y familiar (state + regional) and joint-taxation reduction; see calc.irpf.minimo_personal_familiar."""
    return _irpf.minimo_personal_familiar(year, _region(load_profile(), region), **kw)


def cuotas_integras(year: int, region: str | None, base_liquidable_general: float, base_liquidable_ahorro: float,
                    minimo_estatal: float, minimo_autonomico: float | None = None, **kw) -> dict:
    return _irpf.cuotas_integras(year, _region(load_profile(), region), base_liquidable_general, base_liquidable_ahorro, minimo_estatal, minimo_autonomico, **kw)


def reduccion_32_3(year: int, rendimiento_neto_tras_32_1_y_32_2: float, **kw) -> dict:
    return _irpf.reduccion_32_3(year, rendimiento_neto_tras_32_1_y_32_2, **kw)


def minoracion_casilla_13(year: int, rendimientos_netos_ejercicio_anterior: float, **kw) -> dict:
    return _m130.minoracion_casilla_13(year, rendimientos_netos_ejercicio_anterior, **kw)


def modelo_130(year: int, quarter: int, cumulative_income: float, cumulative_expenses: float,
               prior_payments: float = 0.0, withholdings: float = 0.0, prior_year_net: float | None = None,
               exempt_70pct_withholding: bool = False, profile: dict | None = None, allow_unverified: bool = False,
               use_fallback: bool = False, previous_turnover: float | None = None) -> dict:
    p = load_profile(profile)
    return _m130.modelo_130(year, quarter, cumulative_income, cumulative_expenses, prior_payments, withholdings,
                            prior_year_net=prior_year_net, exempt_70pct_withholding=exempt_70pct_withholding,
                            previous_turnover=previous_turnover, region=_region(p, None, required=False), allow_unverified=allow_unverified,
                            use_fallback=use_fallback)


def modelo_303(year: int, quarter: int, sales: list[dict] | None = None, purchases: list[dict] | None = None,
               carry_in: float = 0.0, profile: dict | None = None, allow_unverified: bool = False,
               use_fallback: bool = False, region: str | None = None) -> dict:
    p = load_profile(profile)
    return _m303.modelo_303(year, quarter, sales, purchases, carry_in=carry_in, region=_region(p, region, allow_state_only=False),
                            allow_unverified=allow_unverified, use_fallback=use_fallback)


def reta_cuota(year: int, net_monthly: float, tarifa_plana: bool | None = None, chosen_base: float | None = None,
               plana_month: int | None = None, plana_extension: bool = False, profile: dict | None = None,
               allow_unverified: bool = False, use_fallback: bool = False, computable: bool = False,
               table: str | None = None) -> dict:
    p = load_profile(profile)
    if tarifa_plana is None:
        tarifa_plana = bool((p.get("tarifa_plana") or {}).get("from"))
    if tarifa_plana and plana_month is None and (p.get("tarifa_plana") or {}).get("from"):
        f = as_date(p["tarifa_plana"]["from"])
        today = dt.date.today()
        plana_month = (today.year - f.year) * 12 + today.month - f.month + 1
    return _reta.reta_cuota(year, net_monthly, tarifa_plana, chosen_base=chosen_base, plana_month=plana_month,
                            plana_extension=plana_extension, computable=computable, table=table, region=_region(p, None, required=False),
                            allow_unverified=allow_unverified, use_fallback=use_fallback)


def reta_regularizacion(year: int, months: int, declared_base: float | list[float], real_net_annual: float,
                        profile: dict | None = None, allow_unverified: bool = False, use_fallback: bool = False) -> dict:
    p = load_profile(profile)
    return _reta.reta_regularizacion(year, months, declared_base, real_net_annual, region=_region(p, None, required=False),
                                     allow_unverified=allow_unverified, use_fallback=use_fallback)


def cash_plan(year: int, profile: dict | None = None, monthly_income: Any = 0.0, monthly_expenses: Any = 0.0,
              options: dict | None = None, allow_unverified: bool = False, use_fallback: bool = False,
              region: str | None = None) -> dict:
    p = load_profile(profile)
    if region:
        p["region"] = region
    return _cash.cash_plan(year, p, monthly_income, monthly_expenses, options=options, allow_unverified=allow_unverified,
                           use_fallback=use_fallback)


def check_expense(text: str) -> dict:
    return kb.check_expense(text)


def search_kb(query: str, limit: int = 8) -> dict:
    hits = kb.search(query, limit=limit)
    return {"result": {"query": query, "hits": hits}, "breakdown": [], "sources": [],
            "warnings": [] if hits else ["no hits (KB may be empty or query unmatched)"]}


def get_rule(param_id: str, year: int, region: str | None = None, allow_unverified: bool = False) -> dict:
    if region is not None:
        region = regions.resolve(region)
    p = rules.get(param_id, year, region, allow_unverified)
    return {"result": p.to_dict(), "breakdown": [], "sources": [source_of(p)],
            "warnings": [] if p.status == "in_force" else [f"status={p.status}"]}


def deadlines(from_date: str | None = None, limit: int = 20, region: str | None = None) -> dict:
    start = as_date(from_date) or dt.date.today()
    rows, srcs, warns = [], [], []
    for y in (start.year, start.year + 1):
        try:
            p = rules.get("calendar.deadlines", y, region or "state_only", allow_unverified=True)
        except rules.RuleError:
            continue
        if p.status != "in_force":
            warns.append(f"calendar.deadlines {y}: status={p.status}")
        srcs.append(source_of(p))
        for d in p.value or []:
            try:
                to = as_date(d.get("to"))
            except ValueError:
                continue
            if to and to >= start:
                rows.append({**{k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in d.items()},
                             "days_left": (to - start).days})
    rows.sort(key=lambda r: r["to"])
    return {"result": {"from_date": start.isoformat(), "deadlines": rows[:limit]}, "breakdown": [], "sources": srcs, "warnings": warns}


def whats_new(since: str | None = None, region: str | None = None) -> dict:
    s = as_date(since) or (dt.date.today() - dt.timedelta(days=30))
    changed, pending = [], []
    for y in rules.available_years():
        for pid, p in rules.all_params(y).items():
            row = {"id": pid, "year": y, "status": p.status, "effective_from": p.effective_from, "verified": p.verified,
                   "url": (p.source or {}).get("url"), "article": (p.source or {}).get("article")}
            row = rules._jsonable(row)
            if p.status in ("pending_convalidation", "announced", "unknown"):
                pending.append(row)
            try:
                dates = [as_date(p.effective_from)] + [as_date((p.verified or {}).get("on"))]
            except ValueError:
                dates = []
            if any(d and d >= s for d in dates):
                changed.append(row)
    return {"result": {"since": s.isoformat(), "new_or_changed": changed, "pending_or_unverified": pending},
            "breakdown": [], "sources": [], "warnings": []}
