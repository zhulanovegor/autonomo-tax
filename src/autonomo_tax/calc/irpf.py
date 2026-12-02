"""Annual IRPF for an autónomo in estimación directa simplificada (EDS).

Flow (every step goes to breakdown[] with the param ids it used):
 ingresos - gastos - cuota RETA = rendimiento neto previo
 - provisiones / gastos de difícil justificación (art. 30.2.4ª RIRPF)
 - reducción art. 32.2 LIRPF (flag), then reducción art. 32.3 LIRPF (flag; ordering assumption, see README of calc)
 + otras rentas generales - reducciones base = base liquidable general; + ahorro = base liquidable del ahorro
 state scale and autonomic scale applied separately; mínimo personal y familiar taxed at each scale
 (state mínimos with the state scale, regional mínimos with the regional scale; art. 56, 57, 63.1.2º, 74)
 individual vs joint (art. 84) when spouse data is given.
"""
from __future__ import annotations

import re
from typing import Any

from .. import regions, rules
from .common import Ctx, apply_scale, r2, to_amount_list

STATE_ONLY = "state_only"   # region value meaning: compute only the state part (no regional rules involved)


def _ctx(year: int, region: str | None, allow_unverified: bool, use_fallback: bool, strict: bool = False) -> Ctx:
    """Ctx for IRPF calculations: region validated against regions.yaml, and its irpf_<code>.yaml must exist for `year`.
    strict=True: a missing region is an error (irpf_annual); otherwise None means 'state_only' (explicit, documented)."""
    if region is None and not strict:
        region = STATE_ONLY
    code = regions.resolve(region)
    regions.require_rules(code, year)
    return Ctx(year, code, allow_unverified, use_fallback)


def is_state_only(region: str | None) -> bool:
    return region is None or region == STATE_ONLY


# --------------------------------------------------------------------------- inputs
def _num(x: Any, default: float = 0.0) -> float:
    return default if x is None else float(x)


def normalise_incomes(incomes: Any) -> list[dict]:
    items = to_amount_list(incomes)
    for it in items:
        it["amount"] = _num(it.get("amount"))
    return items


def normalise_expenses(expenses: Any) -> list[dict]:
    if isinstance(expenses, dict) and not ("amount" in expenses):
        # {"general": 1000, "reta": 3000}
        items = [{"amount": float(v), "kind": k} for k, v in expenses.items() if isinstance(v, (int, float))]
    else:
        items = to_amount_list(expenses)
    for it in items:
        it["amount"] = _num(it.get("amount"))
        it.setdefault("kind", "general")
    return items


# --------------------------------------------------------------------------- reductions
_FORMULA = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*\*\s*\(\s*(\w+)\s*-\s*(\d+(?:\.\d+)?)\s*\)\s*$")


def eval_amount(amount: Any, variables: dict[str, float]) -> float:
    """Tier amount: a number, or the string formula "A - K * (var - OVER)" as stored in data/rules (floored at 0)."""
    if isinstance(amount, (int, float)):
        return float(amount)
    m = _FORMULA.match(str(amount))
    if not m:
        raise ValueError(f"unsupported amount formula in rules: {amount!r}")
    base, k, var, over = float(m[1]), float(m[2]), m[3], float(m[4])
    if var not in variables:
        raise ValueError(f"formula {amount!r} needs variable {var!r}; have {sorted(variables)}")
    return max(0.0, base - k * (variables[var] - over))


def _tier_matches(t: dict, x: float) -> bool:
    """Tier bounds as stored in the rules: *_up_to (inclusive), *_above (exclusive), net_below (exclusive)."""
    up = t.get("net_up_to", t.get("income_up_to"))
    above = t.get("net_above", t.get("income_above"))
    below = t.get("net_below")
    if above is not None and x <= float(above):
        return False
    if up is not None and x > float(up):
        return False
    if below is not None and x >= float(below):
        return False
    return True


def reduction_32_2(ctx: Ctx, kind: str | None, net: float, other_income: float, disability: str | None = None) -> tuple[float, str | None]:
    """Art. 32.2 LIRPF (real shape of activity.reduction_32_2: art_32_2_1 / art_32_2_3).

    kind 'dependent' -> art. 32.2.1º (caller attests the art. 32.2.2º requirements): base_reduction + additional tier
    (only if other income <= additional_only_if_other_income_not_above) + disability increase ('d33' | 'd65' | 'assistance').
    kind 'other'     -> art. 32.2.3º (requirements of 32.2.2º NOT met; total non-exempt income = net + other_income < 12,000).
    Result never exceeds `net` (art. 32.2.4º: the result cannot be negative).
    """
    if not kind or net <= 0:
        return 0.0, None
    v = ctx.p("activity.reduction_32_2")
    if kind == "dependent":
        t = v["art_32_2_1"]
        amount = float(t["base_reduction"])
        note = "art. 32.2.1º: base reduction"
        lim = t.get("additional_only_if_other_income_not_above")
        if lim is not None and other_income > float(lim):
            note += f"; additional tier not applicable: other income {other_income} exceeds {lim}"
        else:
            for tier in t["additional_tiers"]:
                if _tier_matches(tier, net):
                    amount += eval_amount(tier["amount"], {"net_income": net})
                    note += " + additional tier"
                    break
        if disability:
            dis = t["disability"]
            key = {"d33": "d33", "d65": "d65_or_assistance", "assistance": "d65_or_assistance"}.get(disability)
            if key is None:
                raise ValueError(f"unknown disability {disability!r} (d33|d65|assistance)")
            amount += float(dis[key])
        return min(amount, net), note
    if kind == "other":
        t = v["art_32_2_3"]
        income = net + other_income
        ctx.warn("art. 32.2.3º: combined cap of 3,700 EUR with art. 20 LIRPF (reducción rendimientos del trabajo) is not modelled")
        if income >= 12000:
            return 0.0, f"total income {income} not below 12000: art. 32.2.3º not applicable"
        for tier in t["tiers"]:
            if _tier_matches(tier, income):
                return min(eval_amount(tier["amount"], {"income": income}), net), "art. 32.2.3º"
        return 0.0, None
    raise ValueError(f"reduction_32_2 kind must be 'dependent' or 'other', got {kind!r}")


def start_reduction(ctx: Ctx, net_after: float) -> float:
    """Art. 32.3 LIRPF: pct of the rendimiento neto positivo ALREADY reduced by art. 32.1/32.2, with the rule's net-income cap."""
    v = ctx.p("activity.start_reduction_pct")
    pct = float(v["pct"]) if isinstance(v, dict) else float(v)
    cap = (v.get("net_income_cap", v.get("max_base")) if isinstance(v, dict) else None)
    base = max(net_after, 0.0)
    if cap is not None:
        base = min(base, float(cap))
    return r2(base * pct)


def reduccion_32_3(year: int, rendimiento_neto_tras_32_1_y_32_2: float, *, allow_unverified: bool = False,
                   use_fallback: bool = False) -> dict:
    """Stand-alone art. 32.3 calculation (the net passed in must already be reduced by arts. 32.1 and 32.2)."""
    ctx = Ctx(year, STATE_ONLY, allow_unverified, use_fallback)
    red = start_reduction(ctx, float(rendimiento_neto_tras_32_1_y_32_2))
    ctx.step("reduccion_32_3", "Reducción art. 32.3 sobre el neto ya minorado por 32.1 y 32.2", red, ["activity.start_reduction_pct"],
             rendimiento_neto_base=r2(rendimiento_neto_tras_32_1_y_32_2))
    return ctx.out({"reduccion_32_3": red, "rendimiento_neto_reducido": r2(float(rendimiento_neto_tras_32_1_y_32_2) - red)})


# --------------------------------------------------------------------------- mínimos
# Arts. 56-61 LIRPF (mínimo del contribuyente 57, descendientes 58, ascendientes 59, discapacidad 60) + 61 (convivencia/
# apportionment). Scope 'state' uses irpf.state.min_*, a region its own irpf.<region>.min_* (art. 56.3 / 2 bis Ley 13/1997 GV).
# `over_65`/`over_75` (taxpayer, ascendants) are ADDITIONAL amounts, `under_3_extra` is an increment, descendant amounts are the
# per-order TOTALS (first/second/third/fourth_plus), disability amounts replace each other (d65 instead of d33) and `assistance`
# is added for >= 65 % or when the person needs third-party help.
DESC_INCOME_LIMIT = 8000.0   # art. 58.1 / 59.1: annual income (excluding exempt) above which no right arises
DESC_OWN_RETURN_LIMIT = 1800.0   # art. 58.1: files own return with income above 1,800 -> no right


def _disability_amount(dd: dict, pct: float | None, assistance: bool = False) -> float:
    pct = float(pct or 0)
    if pct < 33:
        return 0.0
    amount = float(dd["d65"] if pct >= 65 else dd["d33"])
    if pct >= 65 or assistance:
        amount += float(dd["assistance"])
    return amount


def descendant_gives_right(d: dict) -> tuple[bool, str | None]:
    """art. 58.1: < 25 years or disabled (>= 33 %), income <= 8,000, and not own return with income > 1,800 (`gives_right` overrides)."""
    if d.get("gives_right") is not None:
        return bool(d["gives_right"]), None if d["gives_right"] else "gives_right=False (input)"
    age, dis = d.get("age"), float(d.get("disability_pct") or 0)
    if not ((age is not None and age < 25) or dis >= 33):
        return False, f"age {age} >= 25 and no disability >= 33%"
    inc = float(d.get("income") or 0)
    if inc > DESC_INCOME_LIMIT:
        return False, f"income {inc} > {DESC_INCOME_LIMIT:.0f}"
    if d.get("files_own_return") and inc > DESC_OWN_RETURN_LIMIT:
        return False, f"files own return with income {inc} > {DESC_OWN_RETURN_LIMIT:.0f}"
    return True, None


def ascendant_gives_right(a: dict) -> tuple[bool, str | None]:
    """art. 59.1: over 65 or disabled (>= 33 %), income <= 8,000 (`gives_right` overrides)."""
    if a.get("gives_right") is not None:
        return bool(a["gives_right"]), None if a["gives_right"] else "gives_right=False (input)"
    age, dis = a.get("age"), float(a.get("disability_pct") or 0)
    if not ((age is not None and age >= 65) or dis >= 33):
        return False, f"age {age} < 65 and no disability >= 33%"
    inc = float(a.get("income") or 0)
    if inc > DESC_INCOME_LIMIT:
        return False, f"income {inc} > {DESC_INCOME_LIMIT:.0f}"
    return True, None


def minimos(
    ctx: Ctx,
    scope: str,
    *,
    taxpayers: list[dict] | None = None,
    descendants: list[dict] | None = None,
    ascendants: list[dict] | None = None,
) -> dict:
    """Mínimo personal y familiar for `scope` ('state' or the region code).

    taxpayers:   [{age, disability_pct, assistance}]  (one person; two in joint taxation: the base amount is applied ONCE,
                 age increments and disability amounts per person)
    descendants: [{age, share (default 1), disability_pct, assistance, income, files_own_return, gives_right, under_3}]
                 ordered by age (oldest first = order of birth); not eligible ones are skipped and do not count for the order.
    ascendants:  [{age, share, disability_pct, assistance, income, gives_right}]
    """
    taxpayers = taxpayers or [{}]
    ids: list[str] = []
    notes: list[str] = []

    def pid(name: str):
        i = f"irpf.state.{name}" if scope == "state" else f"irpf.{scope}.{name}"
        try:
            v = ctx.p(i)
        except rules.RuleError as e:   # region without own mínimos: art. 56.3 -> state amounts, loudly
            if scope == "state":
                raise
            ctx.warn(f"{i} unavailable ({e}); falling back to irpf.state.{name}")
            i = f"irpf.state.{name}"
            v = ctx.p(i)
        ids.append(i)
        return v

    tp = pid("min_taxpayer")
    dd = pid("min_disability")
    personal = float(tp["base"])
    disability = 0.0
    for t in taxpayers:
        age = t.get("age")
        if age is not None and age >= 65:
            personal += float(tp.get("over_65") or 0)
        if age is not None and age >= 75:
            personal += float(tp.get("over_75") or 0)
        disability += _disability_amount(dd, t.get("disability_pct"), bool(t.get("assistance")))

    desc = 0.0
    eligible = []
    for d in descendants or []:
        ok, why = descendant_gives_right(d)
        if ok and float(d.get("share", 1.0)) > 0:
            eligible.append(d)
        else:
            notes.append(f"descendant age={d.get('age')} gives no right: {why or 'share 0'}")
    eligible.sort(key=lambda d: -(d["age"] if d.get("age") is not None else -1))
    if eligible:
        dp = pid("min_descendants")
        for i, d in enumerate(eligible):
            share = float(d.get("share", 1.0))
            order = dp["first"] if i == 0 else dp["second"] if i == 1 else dp["third"] if i == 2 else dp["fourth_plus"]
            amt = float(order)
            age = d.get("age")
            if d.get("under_3") or (d.get("under_3") is None and age is not None and age < 3):
                amt += float(dp.get("under_3_extra") or 0)
            desc += amt * share
            disability += _disability_amount({**dd, **(dd.get("descendants_override") or {})}, d.get("disability_pct"), bool(d.get("assistance"))) * share

    asc = 0.0
    asc_el = []
    for a in ascendants or []:
        ok, why = ascendant_gives_right(a)
        if ok and float(a.get("share", 1.0)) > 0:
            asc_el.append(a)
        else:
            notes.append(f"ascendant age={a.get('age')} gives no right: {why or 'share 0'}")
    if asc_el:
        ap = pid("min_ascendants")
        for a in asc_el:
            share = float(a.get("share", 1.0))
            amt = float(ap["over_65"])
            if a.get("age") is not None and a["age"] >= 75:
                amt += float(ap.get("over_75") or 0)
            asc += amt * share
            disability += _disability_amount({**dd, **(dd.get("ascendants_override") or {})}, a.get("disability_pct"), bool(a.get("assistance"))) * share

    return {
        "personal": personal,
        "descendants": desc,
        "ascendants": asc,
        "disability": disability,
        "total": personal + desc + asc + disability,
        "params": ids,
        "notes": notes,
    }


def minimo_personal_familiar(
    year: int,
    region: str | None,
    *,
    tributacion: str = "individual",
    taxpayers: list[dict] | None = None,
    descendants: list[dict] | None = None,
    ascendants: list[dict] | None = None,
    cohabiting_other_parent: bool = False,
    allow_unverified: bool = False,
    use_fallback: bool = False,
) -> dict:
    """State and regional mínimo personal y familiar (arts. 56-61, 63.1.2º, 74 LIRPF) plus the art. 84.2 joint reduction.

    tributacion: 'individual' | 'joint_marriage' (art. 84.2.3º) | 'joint_single_parent' (art. 84.2.4º; the 2,150 reduction does
    not apply when the progenitors live together: cohabiting_other_parent=True).
    region: a region with rules (irpf.<region>.min_*) or 'state_only' / None (autonomic mínimo not computed -> None).
    """
    if tributacion not in ("individual", "joint_marriage", "joint_single_parent"):
        raise ValueError(f"unknown tributacion {tributacion!r}")
    ctx = _ctx(year, region, allow_unverified, use_fallback)
    region = ctx.region
    fam = dict(taxpayers=taxpayers, descendants=descendants, ascendants=ascendants)
    ms = minimos(ctx, "state", **fam)
    ctx.step("minimo.estatal", "Mínimo personal y familiar estatal (arts. 57-60 LIRPF)", r2(ms["total"]), ms["params"], detail=ms)
    mr = None
    if not is_state_only(region):
        mr = minimos(ctx, region, **fam)
        ctx.step("minimo.autonomico", f"Mínimo personal y familiar autonómico ({region}; art. 56.3 LIRPF)", r2(mr["total"]), mr["params"], detail=mr)
    red, rid = 0.0, None
    if tributacion == "joint_marriage":
        rid = "irpf.state.joint_reduction_marriage"
        red = float(ctx.p(rid))
    elif tributacion == "joint_single_parent":
        rid = "irpf.state.joint_reduction_single_parent"
        if cohabiting_other_parent:
            ctx.step("joint.reduccion", "Reducción monoparental no aplicable: conviven ambos progenitores (art. 84.2.4º)", 0.0, [rid])
        else:
            red = float(ctx.p(rid))
    if red:
        ctx.step("joint.reduccion", f"Reducción tributación conjunta (art. 84.2): {tributacion}", r2(red), [rid])
    return ctx.out({
        "minimo_personal_familiar_estatal": r2(ms["total"]),
        "minimo_personal_familiar_autonomico": r2(mr["total"]) if mr else None,
        "reduccion_base_tributacion_conjunta": r2(red),
        "detalle_estatal": ms,
        "detalle_autonomico": mr,
    })


def _family_from_profile(profile: dict, opts: dict, year: int, share: float) -> tuple[dict, dict]:
    """(taxpayer family kwargs, spouse info) from profile.family / options. Counts are expanded into persons."""
    fam = profile.get("family") or {}
    by = profile.get("birth_year")
    t_age = (int(year) - int(by)) if by else None
    dis = opts.get("disability") or fam.get("taxpayer_disability") or []
    t = {"age": t_age}
    if isinstance(dis, str):
        dis = [dis]
    if "d65" in dis:
        t["disability_pct"] = 65
    elif "d33" in dis:
        t["disability_pct"] = 33
    if "assistance" in dis:
        t["assistance"] = True
    if fam.get("descendants") or opts.get("descendants"):
        kids = [dict(d) for d in (opts.get("descendants") or fam.get("descendants"))]
    else:
        n3, nu3 = int(fam.get("children_3_plus", 0) or 0), int(fam.get("children_under_3", 0) or 0)
        kids = [{"age": 10} for _ in range(n3)] + [{"age": 1} for _ in range(nu3)]
    for k in kids:
        k.setdefault("share", share)
    if fam.get("ascendants") or opts.get("ascendants"):
        ascs = [dict(a) for a in (opts.get("ascendants") or fam.get("ascendants"))]
    else:
        n65 = int(opts.get("ascendants_over65", fam.get("ascendants_over_65", 0)) or 0)
        n75 = int(opts.get("ascendants_over75", fam.get("ascendants_over_75", 0)) or 0)
        ascs = [{"age": 80} for _ in range(n75)] + [{"age": 70} for _ in range(max(n65 - n75, 0))]
    return {"taxpayers": [t], "descendants": kids, "ascendants": ascs}, {}


# --------------------------------------------------------------------------- core tax
def tax_part(base_g: float, base_s: float, minimum: float, scale_g: list, scale_s: list) -> dict:
    """Cuota íntegra of one level (state or regional), art. 63.1 / 74 LIRPF.

    scale(BLG) + scale(BLA) - scale(min(minimo, BLG)) - scale_savings(min(minimo excess over BLG, BLA)).
    """
    bg, bs = max(base_g, 0.0), max(base_s, 0.0)
    m_g = min(minimum, bg)
    m_s = min(max(minimum - m_g, 0.0), bs)
    gen_gross = r2(apply_scale(bg, scale_g))
    gen_min = r2(apply_scale(m_g, scale_g))
    sav_gross = r2(apply_scale(bs, scale_s))
    sav_min = r2(apply_scale(m_s, scale_s))
    return {
        "general_gross": gen_gross,
        "general_on_minimum": gen_min,
        "savings_gross": sav_gross,
        "savings_on_minimum": sav_min,
        "total": r2(gen_gross - gen_min + sav_gross - sav_min),
    }


def _levels(ctx: Ctx, tag: str, blg: float, bla: float, min_state: float, min_reg: float | None) -> tuple[dict, dict | None]:
    sg, ss = ctx.p("irpf.state.general_scale"), ctx.p("irpf.state.savings_scale")
    if blg < 0:
        ctx.warn(f"{tag}: base liquidable general is negative ({blg}); treated as 0 (loss carry-forward, art. 49 LIRPF, not modelled)")
    st = tax_part(blg, bla, min_state, sg, ss)
    ctx.step(f"{tag}.state_scale", "Cuota estatal: escalas general+ahorro menos escala sobre mínimo (art. 63.1)",
             st["total"], ["irpf.state.general_scale", "irpf.state.savings_scale"], detail=st, minimo=r2(min_state))
    if is_state_only(ctx.region):
        ctx.warn("region=state_only: only the state part is computed; autonomic cuota/mínimo are None")
        return st, None
    rg, rs = ctx.p(ctx.rid("general_scale")), ctx.p(ctx.rid("savings_scale"))
    rg_ = tax_part(blg, bla, float(min_reg), rg, rs)
    ctx.step(f"{tag}.regional_scale", f"Cuota autonómica ({ctx.region}): escalas menos escala sobre mínimo (art. 74)",
             rg_["total"], [ctx.rid("general_scale"), ctx.rid("savings_scale")], detail=rg_, minimo=r2(min_reg))
    return st, rg_


def cuotas_integras(
    year: int,
    region: str | None,
    base_liquidable_general: float,
    base_liquidable_ahorro: float,
    minimo_estatal: float,
    minimo_autonomico: float | None = None,
    *,
    allow_unverified: bool = False,
    use_fallback: bool = False,
) -> dict:
    """Cuotas íntegras from given bases and mínimos (arts. 63.1, 66, 74, 76 LIRPF), without the activity-income steps."""
    ctx = _ctx(year, region, allow_unverified, use_fallback)
    region = ctx.region
    if not is_state_only(region) and minimo_autonomico is None:
        raise ValueError("minimo_autonomico is required when a region is given (or use region='state_only')")
    st, rg = _levels(ctx, "cuotas", float(base_liquidable_general), float(base_liquidable_ahorro), float(minimo_estatal), minimo_autonomico)
    return ctx.out({
        "base_liquidable_general": r2(base_liquidable_general),
        "base_liquidable_ahorro": r2(base_liquidable_ahorro),
        "minimo_personal_familiar_estatal": r2(minimo_estatal),
        "minimo_personal_familiar_autonomico": None if rg is None else r2(minimo_autonomico),
        "cuota_integra_estatal": st["total"],
        "cuota_integra_autonomica": None if rg is None else rg["total"],
        "cuota_integra": None if rg is None else r2(st["total"] + rg["total"]),
    })


def compute_option(
    ctx: Ctx,
    tag: str,
    blg: float,
    bla: float,
    min_state: float,
    min_reg: float | None,
    regional_deductions: float,
    retenciones: float,
    pagos: float,
) -> dict:
    st, rg_ = _levels(ctx, tag, blg, bla, min_state, min_reg)
    if rg_ is None:   # state_only
        return {
            "base_liquidable_general": r2(blg), "base_liquidable_ahorro": r2(bla),
            "minimo_estatal": r2(min_state), "minimo_autonomico": None,
            "cuota_integra_estatal": st["total"], "cuota_integra_autonomica": None, "cuota_integra": None,
            "deducciones_autonomicas": None, "cuota_liquida": None,
            "retenciones": r2(retenciones), "pagos_fraccionados": r2(pagos), "cuota_diferencial": None, "tipo_medio": None,
        }
    integra = r2(st["total"] + rg_["total"])
    ctx.step(f"{tag}.cuota_integra", "Cuota íntegra = estatal + autonómica", integra)
    ded = min(r2(regional_deductions), rg_["total"])
    liquida = r2(integra - ded)
    ctx.step(f"{tag}.cuota_liquida", "Cuota líquida = íntegra - deducciones autonómicas", liquida,
             [ctx.rid("deductions")] if regional_deductions else [])
    dif = r2(liquida - retenciones - pagos)
    ctx.step(f"{tag}.cuota_diferencial", "Cuota diferencial = líquida - retenciones - pagos fraccionados (130); negativo = a devolver",
             dif, ["activity.withholding_professional"] if retenciones else [],
             retenciones=r2(retenciones), pagos_fraccionados=r2(pagos))
    return {
        "base_liquidable_general": r2(blg),
        "base_liquidable_ahorro": r2(bla),
        "minimo_estatal": r2(min_state),
        "minimo_autonomico": r2(min_reg),
        "cuota_integra_estatal": st["total"],
        "cuota_integra_autonomica": rg_["total"],
        "cuota_integra": integra,
        "deducciones_autonomicas": ded,
        "cuota_liquida": liquida,
        "retenciones": r2(retenciones),
        "pagos_fraccionados": r2(pagos),
        "cuota_diferencial": dif,
        "tipo_medio": round(liquida / (blg + bla), 4) if (blg + bla) > 0 else 0.0,
    }


# --------------------------------------------------------------------------- main
def irpf_annual(
    year: int,
    profile: dict | None = None,
    incomes: Any = None,
    expenses: Any = None,
    *,
    options: dict | None = None,
    region: str | None = None,
    allow_unverified: bool = False,
    use_fallback: bool = False,
) -> dict:
    """Annual IRPF, EDS. See module docstring. region 'state_only' computes only the state part.
    use_fallback=True uses `fallback_value` of pending_convalidation params (e.g. 2026 difficult expenses 5% / 2,000).

    options (all optional): start_reduction (bool, art. 32.3), reduction_32_2 ('dependent'|'other'|None),
    other_income (for 32.2.2º condition), pagos_fraccionados, withholdings, savings_income,
    other_general_income, base_reductions, regional_deductions [{id, amount}], spouse_withholdings,
    spouse_savings_income, descendants_share_taxpayer, disability [..], ascendants_over65/over75, descendants / ascendants
    (lists, see minimos()), reduction_32_2_disability ('d33'|'d65'|'assistance').
    Art. 32.2.1º ('dependent') is incompatible with the 5% difficult-to-justify expenses (art. 30.2.4ª) in modalidad simplificada.
    """
    profile = profile or {}
    opts = dict(options or {})
    ctx = _ctx(year, region or profile.get("region"), allow_unverified, use_fallback, strict=True)
    region = ctx.region
    fam = profile.get("family") or {}

    def flag(name, default=None):
        return opts.get(name, profile.get(name, default))

    # ---- rendimiento
    inc = normalise_incomes(incomes)
    exp = normalise_expenses(expenses)
    ingresos = r2(sum(i["amount"] for i in inc))
    ctx.step("ingresos", "Ingresos íntegros (sin IVA)", ingresos)

    ho = profile.get("home_office") or {}
    ratio = (float(ho["office_m2"]) / float(ho["total_m2"])) if ho.get("office_m2") and ho.get("total_m2") else None
    gastos, reta = 0.0, 0.0
    for e in exp:
        amt, kind = e["amount"], e.get("kind", "general")
        used: list[str] = []
        if kind == "reta":
            reta += amt
            continue
        if kind == "home_supplies":
            v = ctx.p("activity.supplies_home_office_pct")
            pct = float(v["pct"] if isinstance(v, dict) else v)
            used.append("activity.supplies_home_office_pct")
            ded = amt * pct * (ratio if ratio is not None else 1.0)
            if ratio is None:
                ctx.warn("home_supplies expense without profile.home_office m2 ratio: m2 proportion not applied")
        elif kind == "health_insurance":
            cap = ctx.p("activity.health_insurance_cap")
            used.append("activity.health_insurance_cap")
            per = float(cap["per_person_disabled" if e.get("disabled") else "per_person"])
            ded = min(amt, per * int(e.get("persons", 1)))
        else:
            ded = amt * float(e.get("deductible_pct", 1.0))
        gastos += ded
        if used:
            ctx.step("gasto." + kind, f"Gasto {kind} deducible", r2(ded), used, importe_bruto=amt)
    gastos, reta = r2(gastos), r2(reta)
    ctx.step("gastos", "Gastos deducibles (sin cuota RETA)", gastos)
    ctx.step("cuota_reta", "Cuota RETA pagada (deducible)", reta)
    previo = r2(ingresos - gastos - reta)
    ctx.step("rendimiento_neto_previo", "Rendimiento neto previo = ingresos - gastos - RETA", previo)

    red_kind = flag("reduction_32_2")
    if red_kind == "dependent":
        dj = 0.0
        ctx.step("gastos_dificil_justificacion", "Gastos de difícil justificación: 0 (incompatibles con la reducción art. 32.2.1º)", dj,
                 ["activity.reduction_32_2"])
    else:
        pct = float(ctx.p("activity.eds.difficult_expenses_pct"))
        cap = float(ctx.p("activity.eds.difficult_expenses_cap"))
        dj = r2(min(max(previo, 0.0) * pct, cap))
        ctx.step("gastos_dificil_justificacion", "Provisiones y gastos de difícil justificación (pct x previo, con tope)", dj,
                 ["activity.eds.difficult_expenses_pct", "activity.eds.difficult_expenses_cap"])
    neto = r2(previo - dj)
    ctx.step("rendimiento_neto", "Rendimiento neto", neto)

    red2, why = reduction_32_2(ctx, red_kind, neto, _num(opts.get("other_income")), opts.get("reduction_32_2_disability"))
    red2 = r2(red2)
    if red_kind:
        ctx.step("reduccion_32_2", "Reducción art. 32.2 LIRPF", red2, ["activity.reduction_32_2"], note=why)
    neto_2 = r2(neto - red2)
    red3 = 0.0
    if flag("start_reduction", False):
        red3 = start_reduction(ctx, neto_2)
        ctx.step("reduccion_32_3", "Reducción 20% inicio de actividad art. 32.3 LIRPF sobre el neto ya minorado por 32.1/32.2 (tope de rendimiento)",
                 red3, ["activity.start_reduction_pct"],
                 note="Aplica solo en el primer periodo con rendimiento neto positivo y el siguiente; la comprobación de requisitos es del usuario.")
    reducido = r2(neto_2 - red3)
    ctx.step("rendimiento_neto_reducido", "Rendimiento neto reducido", reducido)

    other_gen = _num(opts.get("other_general_income"))
    base_red = _num(opts.get("base_reductions"))
    if other_gen:
        ctx.step("otras_rentas_generales", "Otras rentas en base general", r2(other_gen))
    if base_red:
        ctx.step("reducciones_base", "Reducciones de la base imponible (input, límites no verificados por el motor)", r2(base_red))
    blg = r2(reducido + other_gen - base_red)
    bla = r2(_num(opts.get("savings_income")))
    ctx.step("base_liquidable_general", "Base liquidable general", blg)
    ctx.step("base_liquidable_ahorro", "Base liquidable del ahorro", bla)

    # ---- retenciones
    if opts.get("withholdings") is not None:
        ret = _num(opts["withholdings"])
    else:
        wp = None
        ret = 0.0
        for i in inc:
            if i.get("withheld") is not None:
                ret += float(i["withheld"])
            elif i.get("withholds_irpf"):
                wp = wp or ctx.p("activity.withholding_professional")
                rate = float(wp["start" if flag("start_reduction", False) else "general"])
                ret += i["amount"] * rate
    pagos = _num(opts.get("pagos_fraccionados"))

    # ---- family / mínimos
    married = bool(fam.get("married"))
    spouse_income = fam.get("spouse_income")
    share = float(opts.get("descendants_share_taxpayer", 0.5 if married else 1.0))
    mk, _ = _family_from_profile(profile, opts, year, share)
    ms = minimos(ctx, "state", **mk)
    mr = None if is_state_only(region) else minimos(ctx, region, **mk)
    ctx.step("minimos", "Mínimo personal y familiar (estatal / autonómico)",
             {"estatal": r2(ms["total"]), "autonomico": None if mr is None else r2(mr["total"])},
             ms["params"] + (mr["params"] if mr else []), detail_estatal=ms, detail_autonomico=mr)

    reg_ded_items = opts.get("regional_deductions") or []
    reg_ded = sum(_num(d.get("amount")) for d in reg_ded_items)
    if reg_ded_items:
        catalog = ctx.p_opt(ctx.rid("deductions"), []) or []
        known = {d.get("id") for d in catalog if isinstance(d, dict)}
        for d in reg_ded_items:
            if d.get("id") not in known:
                ctx.warn(f"regional deduction '{d.get('id')}' not in {ctx.rid('deductions')} catalog: amount taken as given")

    individual = compute_option(ctx, "individual", blg, bla, ms["total"], None if mr is None else mr["total"], reg_ded, ret, pagos)

    joint = spouse_ind = cheaper = None
    saving = None
    if married and spouse_income is not None and is_state_only(region):
        ctx.warn("married with spouse_income but region=state_only: joint vs individual comparison needs the regional part; skipped")
    elif married and spouse_income is not None:
        spouse_age = (int(year) - int(fam["spouse_birth_year"])) if fam.get("spouse_birth_year") else None
        s_blg, s_bla = _num(spouse_income), _num(opts.get("spouse_savings_income"))
        s_ret = _num(opts.get("spouse_withholdings"))
        sp = {"taxpayers": [{"age": spouse_age}], "descendants": [dict(d, share=1 - d["share"]) for d in mk["descendants"]],
              "ascendants": []}
        sms, smr = minimos(ctx, "state", **sp), minimos(ctx, region, **sp)
        spouse_ind = compute_option(ctx, "spouse_individual", s_blg, s_bla, sms["total"], smr["total"], 0.0, s_ret, 0.0)
        # joint (art. 84): sum bases, reduction art. 84.2.3º; mínimo: personal base ONCE, age/disability per person, family in full
        red = float(ctx.p("irpf.state.joint_reduction_marriage"))
        jb_g, jb_s = blg + s_blg, bla + s_bla
        red_g = min(red, max(jb_g, 0.0))
        red_s = min(red - red_g, max(jb_s, 0.0))
        ctx.step("joint.reduccion", "Reducción tributación conjunta (art. 84.2.3º)", r2(red_g + red_s),
                 ["irpf.state.joint_reduction_marriage"])
        jk = {"taxpayers": mk["taxpayers"] + [{"age": spouse_age}],
              "descendants": [dict(d, share=1.0) for d in mk["descendants"]], "ascendants": mk["ascendants"]}
        jms, jmr = minimos(ctx, "state", **jk), minimos(ctx, region, **jk)
        joint = compute_option(ctx, "joint", jb_g - red_g, jb_s - red_s, jms["total"], jmr["total"], reg_ded, ret + s_ret, pagos)
        joint["reduccion_base_tributacion_conjunta"] = r2(red_g + red_s)
        fam_ind = r2(individual["cuota_liquida"] + spouse_ind["cuota_liquida"])
        saving = r2(fam_ind - joint["cuota_liquida"])
        cheaper = "joint" if saving > 0 else "individual"
        ctx.step("compare", "Comparación individual (ambos cónyuges) vs conjunta, por cuota líquida", {
            "individual_total": fam_ind, "joint": joint["cuota_liquida"], "joint_saves": saving, "cheaper": cheaper})
    elif married:
        ctx.warn("married but family.spouse_income missing: joint taxation (art. 84) not evaluated")

    chosen = joint if cheaper == "joint" else individual
    result = {
        "ingresos": ingresos,
        "gastos_deducibles": r2(gastos + reta),   # incl. cuota RETA (AEAT manual "Total gastos")
        "gastos_deducibles_sin_reta": gastos,
        "cuota_reta": reta,
        "rendimiento_neto_previo": previo,
        "gastos_dificil_justificacion": dj,
        "rendimiento_neto": neto,
        "reduccion_32_2": red2,
        "reduccion_32_3": red3,
        "rendimiento_neto_reducido": reducido,
        "individual": individual,
        "spouse_individual": spouse_ind,
        "joint": joint,
        "cheaper": cheaper,
        "joint_saving": saving,
        "chosen": "joint" if cheaper == "joint" else "individual",
        # flat keys (golden-case contract); values of the chosen option
        "base_liquidable_general": chosen["base_liquidable_general"],
        "base_liquidable_ahorro": chosen["base_liquidable_ahorro"],
        "minimo_personal_familiar_estatal": chosen["minimo_estatal"],
        "minimo_personal_familiar_autonomico": chosen["minimo_autonomico"],
        "cuota_integra_estatal": chosen["cuota_integra_estatal"],
        "cuota_integra_autonomica": chosen["cuota_integra_autonomica"],
        "cuota_integra": chosen["cuota_integra"],
        "cuota_diferencial": chosen["cuota_diferencial"],
        "cuota_liquida": chosen["cuota_liquida"],
    }
    return ctx.out(result)
