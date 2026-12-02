"""Modelo 130: quarterly cumulative pago fraccionado (EDS).

Casillas (AEAT form logic):
  net_cum = ingresos acumulados - gastos acumulados (gastos include cuota RETA)
  difficult expenses (pct, cap) applied to positive net_cum -> rendimiento neto
  rate x rendimiento neto - pagos de trimestres anteriores - retenciones - deducción art. 110.3.c = resultado
  negative result => pay 0 and carry (the cumulative scheme absorbs it in later quarters)
"""
from __future__ import annotations

from .common import Ctx, r2


def _tiers_110_3c(ctx: Ctx) -> tuple[list[dict], float | None]:
    v = ctx.p("activity.m130.deduction_110_3c")
    if isinstance(v, dict):
        return list(v["tiers"]), v.get("applies_if_previous_year_net_income_up_to")
    return list(v), None   # legacy flat list shape (test fixtures)


def minoracion_por_trimestre(ctx: Ctx, prior_year_net: float | None) -> float:
    """Art. 110.3.c RIRPF: amount (EUR per quarter) by previous-year net income; 0 above the table (casilla 13)."""
    if prior_year_net is None:
        return 0.0
    tiers, max_net = _tiers_110_3c(ctx)
    if max_net is not None and prior_year_net > float(max_net):
        return 0.0
    for t in tiers:
        lo, hi = t.get("net_from"), t.get("net_up_to")
        if (lo is None or prior_year_net >= float(lo)) and (hi is None or prior_year_net <= float(hi)):
            return float(t.get("amount", t.get("amount_per_quarter", 0.0)))
    return 0.0


def minoracion_casilla_13(
    year: int,
    rendimientos_netos_ejercicio_anterior: float,
    *,
    allow_unverified: bool = False,
    use_fallback: bool = False,
) -> dict:
    """Per-quarter minoración of the modelo 130 (casilla 13, art. 110.3.c RIRPF) from the previous year's net income."""
    ctx = Ctx(year, "state_only", allow_unverified, use_fallback)
    amt = r2(minoracion_por_trimestre(ctx, float(rendimientos_netos_ejercicio_anterior)))
    ctx.step("minoracion_casilla_13", "Minoración art. 110.3.c RIRPF por trimestre", amt, ["activity.m130.deduction_110_3c"],
             rendimientos_netos_ejercicio_anterior=r2(rendimientos_netos_ejercicio_anterior))
    return ctx.out({"minoracion_casilla_13": amt})


def _rate(ctx: Ctx, year: int, previous_turnover: float | None) -> float:
    v = ctx.p("activity.m130.rate")
    if not isinstance(v, dict):
        return float(v)
    general, reduced, thr = v.get("general"), v.get("reduced"), v.get("turnover_threshold")
    if reduced is None:
        return float(general)
    if previous_turnover is None:
        ctx.warn(f"activity.m130.rate ({year}): reduced rate {reduced} applies if the previous INCN < {thr}; "
                 f"previous_turnover not given -> general rate {general} used")
        return float(general)
    return float(reduced if float(previous_turnover) < float(thr) else general)


def modelo_130(
    year: int,
    quarter: int,
    cumulative_income: float,
    cumulative_expenses: float,
    prior_payments: float = 0.0,
    withholdings: float = 0.0,
    *,
    prior_year_net: float | None = None,
    exempt_70pct_withholding: bool = False,
    previous_turnover: float | None = None,
    region: str | None = None,
    allow_unverified: bool = False,
    use_fallback: bool = False,
) -> dict:
    """cumulative_* are year-to-date through `quarter`. prior_payments = sum of 130 paid in earlier quarters
    (net of any carry already used). withholdings = year-to-date retenciones suffered.
    prior_year_net: previous-year rendimiento neto, only to look up the art. 110.3.c deduction (omit if not applicable).
    previous_turnover: previous-year INCN, only for the 2027 reduced rate (activity.m130.rate.reduced)."""
    if quarter not in (1, 2, 3, 4):
        raise ValueError("quarter must be 1..4")
    ctx = Ctx(year, region, allow_unverified, use_fallback)
    if exempt_70pct_withholding:
        rule = ctx.param("activity.m130.exemption_70pct_withholding")
        ctx.step("exempt", "Exento de 130: al menos el 70% de los ingresos del año anterior con retención (art. 109.1 RIRPF)", 0.0,
                 ["activity.m130.exemption_70pct_withholding"], note=str(rule.value))
        return ctx.out({"quarter": quarter, "payment": 0.0, "pago_130": 0.0, "carry_forward": 0.0, "exempt": True})

    rate = _rate(ctx, year, previous_turnover)
    ctx.step("rate", f"Tipo pago fraccionado {year}", rate, ["activity.m130.rate"])
    net = r2(cumulative_income - cumulative_expenses)
    ctx.step("net_cum", "Ingresos - gastos acumulados", net)
    pct = float(ctx.p("activity.eds.difficult_expenses_pct"))
    cap = float(ctx.p("activity.eds.difficult_expenses_cap"))
    dj = r2(min(max(net, 0.0) * pct, cap))
    ctx.step("difficult", "Gastos de difícil justificación (tope anual, no por trimestre)", dj,
             ["activity.eds.difficult_expenses_pct", "activity.eds.difficult_expenses_cap"])
    base = r2(max(net - dj, 0.0))
    ctx.step("rendimiento_neto", "Rendimiento neto acumulado (>= 0)", base)
    gross = r2(base * rate)
    ctx.step("gross", "Tipo x rendimiento neto", gross, ["activity.m130.rate"])
    pre = r2(gross - prior_payments - withholdings)
    ctx.step("after_prior", "- pagos anteriores - retenciones", pre)
    ded = 0.0
    if prior_year_net is not None:
        ded_full = r2(minoracion_por_trimestre(ctx, prior_year_net) * quarter)
        ded = min(ded_full, max(pre, 0.0))
        ctx.step("deduction_110_3c", "Deducción art. 110.3.c RIRPF (acumulada por trimestres, limitada al importe positivo)", r2(ded),
                 ["activity.m130.deduction_110_3c"], available=ded_full)
    result = r2(pre - ded)
    payment = max(result, 0.0)
    carry = r2(-result) if result < 0 else 0.0
    ctx.step("payment", "Resultado a ingresar (nunca negativo)", payment, note="Negativo: se arrastra a trimestres siguientes" if carry else None)
    return ctx.out({
        "quarter": quarter,
        "rendimiento_neto_acumulado": base,
        "gross_cuota": gross,
        "deduction_110_3c": r2(ded),
        "minoracion_casilla_13": r2(minoracion_por_trimestre(ctx, prior_year_net)) if prior_year_net is not None else 0.0,
        "payment": r2(payment),
        "pago_130": r2(payment),
        "carry_forward": carry,
        "exempt": False,
    })
