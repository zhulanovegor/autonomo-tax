"""Cash plan: how much to set aside per month / quarter (130, 303, RETA, expected Renta balance next spring).

Assumptions (listed in warnings): monthly_expenses are net of VAT and exclude the RETA cuota; RETA bracket from the
average net monthly of active months; Renta balance spread evenly over active months and payable in the following
Renta campaign; 303 quarterly negatives are carried (nothing to set aside).
"""
from __future__ import annotations

from typing import Any

from .. import regions
from ..profile import as_date
from .common import r2
from .irpf import irpf_annual
from .m130 import modelo_130
from .m303 import modelo_303
from .reta import reta_cuota, reta_regularizacion

MONTHS = range(1, 13)


def _series(v: Any, active: list[bool]) -> list[float]:
    if isinstance(v, (list, tuple)):
        if len(v) != 12:
            raise ValueError("monthly series must have 12 values")
        return [float(x) for x in v]
    return [float(v or 0.0) if active[i] else 0.0 for i in range(12)]


def _active_months(year: int, profile: dict) -> list[bool]:
    alta = as_date(profile.get("alta_date"))
    if alta is None or alta.year < year:
        return [True] * 12
    if alta.year > year:
        return [False] * 12
    return [m >= alta.month for m in MONTHS]


def _client_kind(c: dict) -> str:
    if str(c.get("country", "")).upper() == "ES":
        return "domestic"
    return "eu_b2b" if c.get("eu") else "non_eu_b2b"


def cash_plan(
    year: int,
    profile: dict | None = None,
    monthly_income: Any = 0.0,
    monthly_expenses: Any = 0.0,
    *,
    options: dict | None = None,
    allow_unverified: bool = False,
    use_fallback: bool = False,
) -> dict:
    profile = profile or {}
    opts = dict(options or {})
    region = regions.resolve(profile.get("region"), allow_state_only=False)
    skip_iva = regions.indirect_tax(region) == "igic"
    active = _active_months(year, profile)
    inc = _series(monthly_income, active)
    exp = _series(monthly_expenses, active)
    n_active = sum(active)
    if n_active == 0:
        raise ValueError(f"profile.alta_date is after {year}: no active months")
    sources: dict[tuple, dict] = {}
    warnings: list[str] = []

    def absorb(res: dict) -> None:
        for s in res.get("sources", []):
            sources[(s["param_id"], s["year"])] = s
        for w in res.get("warnings", []):
            if w not in warnings:
                warnings.append(w)

    # ---- RETA per month
    avg_net = sum(inc[i] - exp[i] for i in range(12) if active[i]) / n_active
    plana = profile.get("tarifa_plana") or {}
    plana_from = as_date(plana.get("from"))
    reta_month = [0.0] * 12
    reta_base = [0.0] * 12
    reta_detail = None
    for i in range(12):
        if not active[i]:
            continue
        pm = None
        if plana_from:
            pm = (year - plana_from.year) * 12 + (i + 1) - plana_from.month + 1
        r = reta_cuota(year, avg_net, bool(plana_from) and pm is not None and pm >= 1, plana_month=pm if pm and pm >= 1 else None,
                       plana_extension=bool(opts.get("plana_extension")), region=region, allow_unverified=allow_unverified, use_fallback=use_fallback)
        absorb(r)
        reta_detail = r["result"]
        reta_month[i], reta_base[i] = r["result"]["cuota"], r["result"]["base"]
    reta_reg = None
    if opts.get("reta_declared_base") is not None:
        rr = reta_regularizacion(year, n_active, opts["reta_declared_base"], sum(inc[i] - exp[i] for i in range(12) if active[i]),
                                 region=region, allow_unverified=allow_unverified, use_fallback=use_fallback)
        absorb(rr)
        reta_reg = rr["result"]

    # ---- 130 and 303 per quarter
    clients = profile.get("clients") or [{"name": "client", "country": "ES", "eu": True}]
    if not profile.get("clients"):
        warnings.append("profile.clients missing: assuming a single Spanish client (21% IVA on all income). Provide clients for B2B-abroad logic.")
    shares = [float(c.get("share", 1 / len(clients))) for c in clients]
    vat_share = float(opts.get("vat_share_of_expenses", 1.0))
    quarters = []
    prior130, cum_inc, cum_exp = 0.0, 0.0, 0.0
    carry303 = 0.0
    for q in (1, 2, 3, 4):
        idx = [3 * (q - 1) + k for k in range(3)]
        cum_inc += sum(inc[i] for i in idx)
        cum_exp += sum(exp[i] + reta_month[i] for i in idx)
        r130 = modelo_130(year, q, cum_inc, cum_exp, prior130, float((opts.get("withholdings_ytd") or {}).get(q, 0.0)),
                          prior_year_net=opts.get("prior_year_net"), exempt_70pct_withholding=bool(opts.get("exempt_70pct_withholding")),
                          region=region, allow_unverified=allow_unverified, use_fallback=use_fallback)
        absorb(r130)
        pay130 = r130["result"]["payment"]
        prior130 += pay130
        q_inc = sum(inc[i] for i in idx)
        sales = [{"base": q_inc * s, "kind": _client_kind(c), "rate": "general"} for c, s in zip(clients, shares) if q_inc]
        q_exp = sum(exp[i] for i in idx)
        purchases = [{"base": q_exp * vat_share, "rate": "general"}] if q_exp and vat_share else []
        if skip_iva:   # Canarias: IGIC / Modelo 420, not IVA / 303 -> nothing computed
            res303, mode303 = 0.0, "skipped_igic"
        else:
            r303 = modelo_303(year, q, sales, purchases, carry_in=carry303, region=region, allow_unverified=allow_unverified, use_fallback=use_fallback)
            absorb(r303)
            carry303 = r303["result"]["carry_out"]
            res303, mode303 = r303["result"]["resultado"], r303["result"]["mode"]
        quarters.append({
            "quarter": q,
            "income": r2(q_inc), "expenses": r2(q_exp), "reta": r2(sum(reta_month[i] for i in idx)),
            "m130": r2(pay130),
            "m303": r2(max(res303, 0.0)), "m303_result": r2(res303), "m303_mode": mode303,
        })

    # ---- annual IRPF (uses the 130 payments as pagos fraccionados)
    incomes_items = []
    for c, s in zip(clients, shares):
        incomes_items.append({"amount": sum(inc) * s, "client": c.get("name"), "withholds_irpf": bool(c.get("withholds_irpf"))})
    exp_items = [{"amount": sum(exp), "kind": "general"}, {"amount": sum(reta_month), "kind": "reta"}]
    irpf_opts = dict(opts)
    irpf_opts.setdefault("pagos_fraccionados", prior130)
    irp = irpf_annual(year, profile, incomes_items, exp_items, options=irpf_opts, region=region, allow_unverified=allow_unverified, use_fallback=use_fallback)
    absorb(irp)
    balance = irp["result"]["cuota_diferencial"]

    # ---- monthly set-aside
    monthly = []
    q_months = {q: [i for i in range(3 * (q - 1), 3 * q) if active[i]] for q in (1, 2, 3, 4)}
    for i in range(12):
        if not active[i]:
            continue
        q = i // 3 + 1
        k = len(q_months[q])
        s130 = quarters[q - 1]["m130"] / k
        s303 = quarters[q - 1]["m303"] / k
        srenta = max(balance, 0.0) / n_active
        total = s130 + s303 + srenta
        monthly.append({
            "month": i + 1, "income": r2(inc[i]), "expenses": r2(exp[i]), "reta": r2(reta_month[i]),
            "set_aside_130": r2(s130), "set_aside_303": r2(s303), "set_aside_renta": r2(srenta),
            "set_aside_total": r2(total), "free_cash": r2(inc[i] - exp[i] - reta_month[i] - total),
        })
    if skip_iva:
        warnings.append(f"Region {region} ({regions.name_of(region)}) uses IGIC (Modelo 420), not IVA: no Modelo 303 is computed and "
                        "nothing is set aside for indirect tax. Ask a gestor about IGIC.")
    warnings += [
        "Assumed: monthly_expenses net of VAT and exclude RETA; RETA bracket from average net monthly of active months; "
        "Renta balance spread evenly over active months; 303 negative quarters carried forward.",
    ]
    result = {
        "year": year,
        "active_months": n_active,
        "quarters": quarters,
        "monthly": monthly,
        "reta_monthly": reta_detail,
        "reta_regularizacion": reta_reg,
        "renta_balance_expected": r2(balance),
        "renta_note": "positive = to pay in the Renta campaign of the following year; negative = refund",
        "total_set_aside": r2(sum(m["set_aside_total"] for m in monthly)),
        "irpf_summary": {k: irp["result"][k] for k in ("rendimiento_neto", "cuota_liquida", "cuota_diferencial", "chosen")},
    }
    breakdown = [
        {"step": "reta", "label": "RETA monthly", "value": r2(sum(reta_month)), "params": ["reta.brackets", "reta.contribution_rate"]},
        {"step": "m130", "label": "Sum of 130 payments", "value": r2(prior130), "params": ["activity.m130.rate"]},
        {"step": "m303", "label": "Sum of 303 payments", "value": r2(sum(q["m303"] for q in quarters)), "params": ["iva.rates"]},
        {"step": "renta", "label": "Expected Renta balance", "value": r2(balance), "params": ["irpf.state.general_scale"]},
    ]
    return {"year": year, "region": region, "result": result, "breakdown": breakdown,
            "sources": list(sources.values()), "warnings": warnings}
