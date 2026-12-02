"""Modelo 303 (IVA, régimen general), one quarter.

sales[]:     {base, rate: 'general'|'reduced'|'super_reduced'|<decimal>, kind: 'domestic'|'eu_b2b'|'non_eu_b2b'|'export'|..., client_business: bool}
purchases[]: {base, rate, vat (optional actual invoice VAT), deductible_pct (default 1), kind: 'domestic'|'eu_reverse_charge'|'import'|..., reverse_charge: bool}
Services to a business established outside Spain (EU or not) are not subject (art. 69.Uno.1º LIVA): no output VAT,
input VAT remains deductible (art. 94.Uno.2º) -> result can be negative (a compensar / devolver).
EU purchases with reverse charge (autorepercusión): devengado = deducible (if fully deductible), net 0.
"""
from __future__ import annotations

from typing import Any

from .. import regions
from .common import Ctx, r2

NOT_SUBJECT_KINDS = {"eu_b2b", "non_eu_b2b", "b2b_abroad", "services_abroad"}
EXEMPT_KINDS = {"export", "intra_eu_goods", "exempt"}
REVERSE_KINDS = {"eu_reverse_charge", "reverse_charge", "non_eu_reverse_charge"}


def _rate(ctx: Ctx, r: Any) -> float:
    if isinstance(r, str):
        return float(ctx.p("iva.rates")[r])
    return float(r)


def modelo_303(
    year: int,
    quarter: int,
    sales: list[dict] | None = None,
    purchases: list[dict] | None = None,
    *,
    carry_in: float = 0.0,
    region: str | None = None,
    allow_unverified: bool = False,
    use_fallback: bool = False,
) -> dict:
    if quarter not in (1, 2, 3, 4):
        raise ValueError("quarter must be 1..4")
    code = regions.resolve(region, allow_state_only=False, what="region (needed to know the indirect tax: IVA vs IGIC)")
    if regions.indirect_tax(code) == "igic":
        raise regions.RegionError(
            f"modelo_303 does not apply to region '{code}' ({regions.name_of(code)}): Canarias has no IVA, it has IGIC "
            f"(Impuesto General Indirecto Canario), declared quarterly on Modelo 420 to the Agencia Tributaria Canaria. "
            f"This engine does not compute IGIC; ask a gestor.")
    ctx = Ctx(year, code, allow_unverified, use_fallback)
    devengado = 0.0
    not_subject = 0.0
    exempt = 0.0
    by_rate: dict[str, float] = {}
    for s in sales or []:
        base = float(s["base"])
        kind = s.get("kind", "domestic")
        if kind in NOT_SUBJECT_KINDS:
            ctx.param("iva.place_of_supply_b2b_services")
            not_subject += base
            ctx.step("sale.not_subject", "Servicio B2B a empresario fuera de España: no sujeto (art. 69.Uno.1º LIVA)", 0.0,
                     ["iva.place_of_supply_b2b_services"], base=r2(base), kind=kind)
            if s.get("client_business") is False:
                ctx.warn("B2B kind with client_business=false: place of supply rule for consumers differs; review (art. 69.Uno.2º)")
            continue
        if kind in EXEMPT_KINDS:
            exempt += base
            ctx.step("sale.exempt", f"Operación exenta ({kind})", 0.0, [], base=r2(base))
            continue
        rt = _rate(ctx, s.get("rate", "general"))
        vat = r2(base * rt)
        devengado += vat
        by_rate[str(rt)] = by_rate.get(str(rt), 0.0) + base
        ctx.step("sale.vat", f"IVA repercutido {rt:.0%}", vat, ["iva.rates"], base=r2(base))
    deducible = 0.0
    reverse_devengado = 0.0
    for p in purchases or []:
        base = float(p["base"])
        kind = p.get("kind", "domestic")
        rt = _rate(ctx, p.get("rate", "general"))
        vat = float(p["vat"]) if p.get("vat") is not None else base * rt
        pct = float(p.get("deductible_pct", 1.0))
        if kind in REVERSE_KINDS or p.get("reverse_charge"):
            vat = base * rt
            reverse_devengado += r2(vat)
            ctx.step("purchase.reverse_charge_devengado", "Autorepercusión (inversión del sujeto pasivo): IVA devengado", r2(vat),
                     ["iva.rates"], base=r2(base))
        ded = r2(vat * pct)
        deducible += ded
        ctx.step("purchase.deductible", "IVA soportado deducible" + (" (art. 94.Uno.2º LIVA)" if not_subject else ""), ded,
                 ["iva.deduction_right_non_subject_exports"] if not_subject else [], base=r2(base), deductible_pct=pct)
    if not_subject and deducible:
        ctx.param("iva.deduction_right_non_subject_exports")
    dev_total = r2(devengado + reverse_devengado)
    ded_total = r2(deducible)
    raw = r2(dev_total - ded_total)
    ctx.step("devengado", "Total IVA devengado", dev_total)
    ctx.step("deducible", "Total IVA deducible", ded_total)
    final = r2(raw - carry_in)
    if carry_in:
        ctx.step("carry_in", "Cuotas a compensar de periodos anteriores", r2(carry_in))
    if final > 0:
        mode, amount = "a_ingresar", final
    elif final < 0:
        mode = "a_devolver_solicitable" if quarter == 4 else "a_compensar"
        amount = final
    else:
        mode, amount = "cero", 0.0
    ctx.step("result", f"Resultado: {mode}", amount,
             note="Negativo en 4T: puede solicitarse devolución o compensar; en otros trimestres se compensa en los siguientes." if final < 0 else None)
    return ctx.out({
        "quarter": quarter,
        "base_by_rate": {k: r2(v) for k, v in by_rate.items()},
        "not_subject_base": r2(not_subject),
        "exempt_base": r2(exempt),
        "devengado": dev_total,
        "deducible": ded_total,
        "resultado": amount,
        "iva_devengado": dev_total,
        "iva_deducible": ded_total,
        "resultado_303": amount,
        "mode": mode,
        "carry_out": r2(-final) if final < 0 else 0.0,
    })
