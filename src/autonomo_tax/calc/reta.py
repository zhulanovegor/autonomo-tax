"""RETA (autónomos) monthly contribution by real net income brackets.

Brackets: reta.brackets = [{net_monthly_from, net_monthly_to, base_min, base_max}], `net_monthly_to: null` = open.
Rendimiento for the bracket = net monthly - generic deduction (reta.generic_expense_deduction_pct).
Cuota = base x reta.contribution_rate (total incl. MEI). Net monthly = (ingresos - gastos)/12, computed *before* the RETA cuota (no circularity).
"""
from __future__ import annotations

from typing import Any

from .common import Ctx, r2


def total_rate(v: Any) -> float:
    if isinstance(v, (int, float)):
        return float(v)
    if "total" in v:
        return float(v["total"])
    split = v.get("split", v)
    return float(sum(float(x) for k, x in split.items() if k in {"cc", "cp", "at_ep", "cese", "fp", "mei"}))


def _in_bracket(b: dict, x: float) -> bool:
    lo, hi = b.get("net_monthly_from"), b.get("net_monthly_to")
    if lo is not None and not (x >= float(lo) if b.get("from_inclusive", True) else x > float(lo)):
        return False
    if hi is not None and not (x <= float(hi) if b.get("to_inclusive", True) else x < float(hi)):
        return False
    return True


def find_bracket(brackets: list[dict], rendimiento: float, table: str | None = None) -> dict:
    """Bracket of reta.brackets containing `rendimiento` (honours from_inclusive/to_inclusive; real data has tables
    'reducida' and 'general'). `table`, if given, must match the table of the bracket found."""
    for b in brackets:
        if _in_bracket(b, rendimiento):
            if table is not None and b.get("table") not in (None, table):
                raise ValueError(f"rendimiento {rendimiento} falls in table {b.get('table')!r}, not {table!r}")
            return b
    # gaps between brackets (e.g. 1166.70 .. 1300 given as to/from): pick nearest lower bracket
    lower = [b for b in brackets if b.get("net_monthly_from") is not None and float(b["net_monthly_from"]) <= rendimiento]
    return lower[-1] if lower else brackets[0]


def generic_deduction_pct(v: Any, societario: bool = False) -> float:
    if isinstance(v, dict):
        return float(v["societarios_305_2_b_e" if societario else "general"])
    return float(v)


def computed_rendimiento(ctx: Ctx, net_monthly: float, computable: bool = False, societario: bool = False) -> float:
    if computable:
        ctx.step("computable", "Rendimiento neto mensual computable (dado; ya con la deducción por gastos genéricos)",
                 r2(net_monthly), [])
        return float(net_monthly)
    pct = generic_deduction_pct(ctx.p("reta.generic_expense_deduction_pct"), societario)
    r = net_monthly * (1 - pct)
    ctx.step("generic_deduction", "Rendimiento neto mensual tras deducción genérica", r2(r), ["reta.generic_expense_deduction_pct"],
             net_monthly=r2(net_monthly))
    return r


def _bshow(b: dict) -> dict:
    return {k: b.get(k) for k in ("table", "tramo", "net_monthly_from", "net_monthly_to", "base_min", "base_max") if k in b}


def reta_cuota(
    year: int,
    net_monthly: float,
    tarifa_plana: bool = False,
    *,
    chosen_base: float | None = None,
    plana_month: int | None = None,
    plana_extension: bool = False,
    computable: bool = False,
    table: str | None = None,
    region: str | None = None,
    allow_unverified: bool = False,
    use_fallback: bool = False,
) -> dict:
    """Monthly RETA. computable=True: `net_monthly` is already the rendimiento neto mensual computable (after the generic
    deduction); table: optional 'reducida'|'general' assertion on the bracket table. tarifa_plana: whether the flat rate is requested; plana_month: 1-based month since alta (default 1).
    plana_extension: caller attests the extension condition (art. 38 ter Ley 20/2007) holds."""
    ctx = Ctx(year, region, allow_unverified, use_fallback)
    brackets = ctx.p("reta.brackets")
    rate = total_rate(ctx.p("reta.contribution_rate"))
    rend = computed_rendimiento(ctx, float(net_monthly), computable)
    b = find_bracket(brackets, rend, table)
    ctx.step("bracket", "Tramo de rendimientos", _bshow(b), ["reta.brackets"])
    bmin, bmax = float(b["base_min"]), float(b["base_max"])
    base = bmin if chosen_base is None else min(max(float(chosen_base), bmin), bmax)
    if chosen_base is not None and base != float(chosen_base):
        ctx.warn(f"chosen_base {chosen_base} outside bracket [{bmin}, {bmax}]; clamped to {base}")
    ctx.step("base", "Base de cotización (mínima del tramo por defecto)", r2(base), ["reta.brackets"])
    standard = r2(base * rate)
    ctx.step("standard_cuota", "Cuota ordinaria = base x tipo total", standard, ["reta.contribution_rate"])
    cuota, plana_applied = standard, False
    if tarifa_plana:
        tp = ctx.p("reta.tarifa_plana")
        m = plana_month or 1
        months = int(tp["months"]) + (int(tp.get("extension_months", 0)) if plana_extension else 0)
        if m <= months:
            cuota, plana_applied = float(tp["monthly"]), True
            ctx.step("tarifa_plana", f"Tarifa plana (mes {m} de {months})", cuota, ["reta.tarifa_plana"])
        else:
            ctx.step("tarifa_plana", f"Tarifa plana agotada (mes {m} > {months}); cuota ordinaria", standard, ["reta.tarifa_plana"])
    return ctx.out({
        "rendimiento_computable": r2(rend),
        "bracket": _bshow(b),
        "base": r2(base),
        "rate": rate,
        "standard_cuota": standard,
        "cuota": r2(cuota),
        "base_cotizacion": r2(base),
        "base_cotizacion_min": r2(bmin),
        "base_cotizacion_max": r2(bmax),
        "cuota_mensual": r2(cuota),
        "tarifa_plana_applied": plana_applied,
    })


def reta_regularizacion(
    year: int,
    months: int,
    declared_base: float | list[float],
    real_net_annual: float,
    *,
    region: str | None = None,
    allow_unverified: bool = False,
    use_fallback: bool = False,
) -> dict:
    """Annual regularización: bracket of the real average monthly net (real_net_annual / months, minus generic deduction)
    vs the base declared/paid. Base below the bracket minimum -> owes (min - declared) x rate per month;
    base above the bracket maximum -> refund (declared - max) x rate per month. `months` = months in alta in the year.
    declared_base: one value (every month) or list of monthly bases."""
    if months <= 0:
        raise ValueError("months must be >= 1")
    ctx = Ctx(year, region, allow_unverified, use_fallback)
    brackets = ctx.p("reta.brackets")
    rate = total_rate(ctx.p("reta.contribution_rate"))
    avg = real_net_annual / months
    ctx.step("avg_net_monthly", "Rendimiento neto medio mensual real", r2(avg))
    rend = computed_rendimiento(ctx, avg)
    b = find_bracket(brackets, rend)
    ctx.step("real_bracket", "Tramo real", _bshow(b), ["reta.brackets"])
    bases = list(declared_base) if isinstance(declared_base, (list, tuple)) else [float(declared_base)] * months
    if len(bases) != months:
        raise ValueError("declared_base list length must equal months")
    bmin, bmax = float(b["base_min"]), float(b["base_max"])
    owed = r2(sum(max(0.0, bmin - x) for x in bases) * rate)
    refund = r2(sum(max(0.0, x - bmax) for x in bases) * rate)
    ctx.step("owed", "A pagar: sum(max(0, base_min_real - base_declarada)) x tipo", owed, ["reta.brackets", "reta.contribution_rate"])
    ctx.step("refund", "A devolver: sum(max(0, base_declarada - base_max_real)) x tipo", refund, ["reta.brackets", "reta.contribution_rate"])
    return ctx.out({
        "months": months,
        "real_bracket": _bshow(b),
        "rendimiento_computable_medio": r2(rend),
        "owed": owed,
        "refund": refund,
        "net": r2(owed - refund),
        "diferencia_regularizacion": r2(owed - refund),  # positive = to pay, negative = refund
        "direction": "pay" if owed > refund else ("refund" if refund > owed else "none"),
    })
