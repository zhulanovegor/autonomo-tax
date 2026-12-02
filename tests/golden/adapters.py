"""Golden-case adapters: map each case's DESCRIPTIVE inputs (as written from AEAT / Seguridad Social sources) to engine kwargs.

Rules of this module
* Explicit mapping only: every input key must be consumed or explicitly acknowledged. Unknown keys raise `AdapterError`
  (the case FAILS; nothing is dropped silently).
* No tax logic lives here. The adapter only renames / restructures inputs (e.g. a list of children with `edad` ->
  descendants with `age`) and sums the raw bookkeeping lines the source gives (e.g. the "ingresos registrados" of a case study).
  Rates, limits, tiers, mínimos and formulas all come from the engine, i.e. from data/rules.
* A case that needs an engine feature that does not exist raises `Unsupported` (the case FAILS with an explanation).
* Region handling: cases name the region in words (aragon, illes_balears, ...); the adapter maps it to the engine code. If
  data/rules/<year>/irpf_<code>.yaml exists the case runs for real (state AND autonomic parts). Only when that file is missing does the
  adapter compute the STATE part and return the autonomic expected keys in `Call.xfail_keys`; the runner compares everything else and,
  only if all of that passes, reports an xfail with the reason "region X not in rules".
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable

from autonomo_tax import api, regions


class AdapterError(Exception):
    """Case inputs do not match what this adapter knows how to map (unknown key / unknown value)."""


class Unsupported(Exception):
    """The case exercises an engine feature that is not implemented (or has no rule data)."""


@dataclass
class Call:
    fn: Callable[..., dict]
    kwargs: dict[str, Any]
    xfail_keys: dict[str, str] = field(default_factory=dict)   # expected key -> reason (cannot be checked, not wrong)


# --------------------------------------------------------------------------- helpers
def _take(inputs: dict, required: set[str], optional: set[str] = frozenset(), where: str = "") -> None:
    keys = set(inputs)
    missing, unknown = required - keys, keys - required - set(optional)
    if missing:
        raise AdapterError(f"{where}: missing input keys {sorted(missing)}")
    if unknown:
        raise AdapterError(f"{where}: unknown input keys {sorted(unknown)} (adapter refuses to drop them silently)")


def _only(d: dict, allowed: set[str], where: str) -> None:
    unknown = set(d) - allowed
    if unknown:
        raise AdapterError(f"{where}: unknown keys {sorted(unknown)}")


def _num(v: Any, where: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise AdapterError(f"{where}: expected a number, got {v!r}")
    return float(v)


_PERCENT = re.compile(r"^(\d+(?:\.\d+)?)%$")


def _percent(s: str, where: str) -> float:
    m = _PERCENT.match(str(s))
    if not m:
        raise AdapterError(f"{where}: cannot read share {s!r} (expected like '50%')")
    return float(m[1]) / 100.0


_REGION_NAMES = {
    "andalucia": "an", "aragon": "ar", "asturias": "as", "principado_de_asturias": "as", "illes_balears": "ib", "baleares": "ib",
    "islas_baleares": "ib", "canarias": "cn", "cantabria": "cb", "castilla_y_leon": "cl", "castilla_la_mancha": "cm",
    "cataluna": "ct", "catalunya": "ct", "extremadura": "ex", "galicia": "ga", "madrid": "md", "comunidad_de_madrid": "md",
    "murcia": "mc", "region_de_murcia": "mc", "la_rioja": "ri", "rioja": "ri", "comunitat_valenciana": "vc",
    "comunidad_valenciana": "vc", "valencia": "vc",
}


def _region(name: str, expected: dict, year: int) -> tuple[str, dict[str, str]]:
    """(engine region, xfail keys). A region whose rules file exists for `year` runs for real; 'state_only' stays state-only;
    a valid region WITHOUT rules -> state part only + autonomic keys xfail ("region X not in rules")."""
    if name == "state_only":
        return name, {}
    code = _REGION_NAMES.get(str(name).lower(), str(name).lower())
    if code not in regions.valid_codes():
        raise AdapterError(f"unknown region {name!r} (not in data/rules/regions.yaml and no name mapping)")
    if regions.has_rules(code, year):
        return code, {}
    reason = f"region {name} not in rules"
    return "state_only", {k: reason for k in expected if "autonomic" in k}


# --------------------------------------------------------------------------- reta_cuota
def _reta_cuota(case: dict) -> Call:
    inp = dict(case["inputs"])
    _take(inp, {"rendimiento_neto_mensual_computable", "tabla"}, where="reta_cuota")
    if inp["tabla"] not in ("general", "reducida"):
        raise AdapterError(f"reta_cuota: unknown tabla {inp['tabla']!r}")
    return Call(api.reta_cuota, dict(year=case["year"], net_monthly=_num(inp["rendimiento_neto_mensual_computable"], "rendimiento"),
                                     tarifa_plana=False, computable=True, table=inp["tabla"]))


# --------------------------------------------------------------------------- modelo_130
def _modelo_130(case: dict) -> Call:
    inp = dict(case["inputs"])
    _take(inp, {"rendimientos_netos_ejercicio_anterior", "trimestre"}, where="modelo_130")
    if inp["trimestre"] != "cualquiera":
        raise AdapterError(f"modelo_130: only trimestre='cualquiera' (per-quarter minoración) is mapped, got {inp['trimestre']!r}")
    return Call(api.minoracion_casilla_13, dict(year=case["year"], rendimientos_netos_ejercicio_anterior=_num(
        inp["rendimientos_netos_ejercicio_anterior"], "rendimientos_netos_ejercicio_anterior")))


# --------------------------------------------------------------------------- irpf_annual: mínimo personal y familiar
_TRIBUTACION = {
    "individual": ("individual", False),
    "conjunta_matrimonio": ("joint_marriage", False),
    "conjunta_monoparental": ("joint_single_parent", False),
    # AEAT example: both progenitors live together -> the 2,150 monoparental reduction does not apply (art. 84.2.4º)
    "conjunta_monoparental_padre_con_hijos_menores": ("joint_single_parent", True),
}
_AGE = {"<65": None}   # source gives only "under 65": no age increments
_REPARTO = {"50%_cada_progenitor": 0.5, "50%": 0.5, "50%_cada_progenitor_excepto_hijo_3": 0.5}
_REPARTO_RENTAS_ALTAS = {"100%_al_progenitor_de_la_unidad": 1.0}
_MINIMO_KEYS = {
    "tributacion", "contribuyente", "contribuyentes", "hijos", "hijos_convivientes_sin_rentas", "descendientes",
    "ascendiente", "ascendientes", "reparto_descendientes", "reparto_descendientes_hijos_sin_rentas_altas",
    "hijo_3_rentas_gt_1800", "aplica_minimo_ascendientes", "hijo_adoptado", "region",
}


def _age(v: Any, where: str) -> int | None:
    if isinstance(v, str):
        if v not in _AGE:
            raise AdapterError(f"{where}: unknown edad {v!r}")
        return _AGE[v]
    return int(_num(v, where))


def _person(d: dict, where: str) -> dict:
    _only(d, {"edad", "discapacidad_pct"}, where)
    out: dict[str, Any] = {"age": _age(d["edad"], where + ".edad")} if "edad" in d else {}
    if "discapacidad_pct" in d:
        out["disability_pct"] = _num(d["discapacidad_pct"], where)
    return out


def _minimo(case: dict) -> Call:
    inp = dict(case["inputs"])
    _take(inp, {"region", "tributacion"}, _MINIMO_KEYS - {"region", "tributacion"}, where="mínimo")
    trib, cohabiting = _TRIBUTACION.get(inp["tributacion"], (None, None))
    if trib is None:
        raise AdapterError(f"mínimo: unknown tributacion {inp['tributacion']!r}")
    expected = case.get("expected") or {}
    region, xfail = _region(inp["region"], expected, case["year"])

    # taxpayers
    taxpayers = []
    if "contribuyente" in inp:
        taxpayers = [_person(inp["contribuyente"], "contribuyente")]
    if "contribuyentes" in inp:
        taxpayers += [_person(c, "contribuyentes") for c in inp["contribuyentes"]]
    taxpayers = taxpayers or [{}]

    # default share of each descendant
    if trib == "joint_marriage":
        default_share = 1.0
        if "reparto_descendientes" in inp:
            raise AdapterError("mínimo: reparto_descendientes with joint marriage is not mapped")
    elif trib == "individual":
        rep = inp.get("reparto_descendientes")
        if rep is None:
            default_share = 1.0
        elif rep in _REPARTO:
            default_share = _REPARTO[rep]
        else:
            raise AdapterError(f"mínimo: unknown reparto_descendientes {rep!r}")
    else:  # joint_single_parent
        rep = inp.get("reparto_descendientes_hijos_sin_rentas_altas")
        if rep is None:
            default_share = 1.0
        elif rep in _REPARTO:
            default_share = _REPARTO[rep]
        else:
            raise AdapterError(f"mínimo: unknown reparto_descendientes_hijos_sin_rentas_altas {rep!r}")
    high_income_share = None
    if "hijo_3_rentas_gt_1800" in inp:
        if inp["hijo_3_rentas_gt_1800"] not in _REPARTO_RENTAS_ALTAS:
            raise AdapterError(f"mínimo: unknown hijo_3_rentas_gt_1800 {inp['hijo_3_rentas_gt_1800']!r}")
        high_income_share = _REPARTO_RENTAS_ALTAS[inp["hijo_3_rentas_gt_1800"]]

    # descendants
    lists = [k for k in ("hijos", "hijos_convivientes_sin_rentas", "descendientes") if k in inp]
    if len(lists) > 1:
        raise AdapterError(f"mínimo: several descendant lists given {lists}")
    kids_in = list(inp[lists[0]]) if lists else []
    if "hijo_adoptado" in inp:
        kids_in.append(dict(inp["hijo_adoptado"]))
    allowed = {"edad", "discapacidad_pct", "mayor_edad_fuera_unidad", "rentas_capital_mobiliario", "declara_individualmente",
               "convive_solo_con_contribuyente", "reparto", "da_derecho", "parentesco", "adoptado_en_2025"}
    descendants = []
    for i, k in enumerate(kids_in):
        w = f"descendiente[{i}]"
        _only(k, allowed, w)
        if k.get("parentesco", "hijo") not in ("hijo", "nieto"):
            raise AdapterError(f"{w}: unknown parentesco {k['parentesco']!r}")
        d: dict[str, Any] = {"age": _age(k["edad"], w), "share": default_share}
        if "discapacidad_pct" in k:
            d["disability_pct"] = _num(k["discapacidad_pct"], w)
        if "rentas_capital_mobiliario" in k:
            d["income"] = _num(k["rentas_capital_mobiliario"], w)
            if d["income"] > 1800 and high_income_share is not None and not k.get("declara_individualmente"):
                d["share"] = high_income_share
        if "declara_individualmente" in k:
            d["files_own_return"] = bool(k["declara_individualmente"])
        if "da_derecho" in k:
            d["gives_right"] = bool(k["da_derecho"])
        if k.get("convive_solo_con_contribuyente"):
            d["share"] = 1.0
        if "reparto" in k:
            d["share"] = _percent(k["reparto"], w + ".reparto")
        if k.get("adoptado_en_2025"):
            d["under_3"] = True          # adoption: the <3 increment runs from the registration of the adoption (art. 58.2)
        # `mayor_edad_fuera_unidad` only says the adult child is not a member of the joint unit; it does not change the mínimo.
        descendants.append(d)

    # ascendants
    asc_in = []
    if "ascendiente" in inp:
        asc_in.append(inp["ascendiente"])
    if "ascendientes" in inp:
        asc_in += list(inp["ascendientes"])
    ascendants = []
    for i, a in enumerate(asc_in):
        w = f"ascendiente[{i}]"
        _only(a, {"edad", "discapacidad_pct", "rentas", "pension_incapacidad_permanente_exenta"}, w)
        asc: dict[str, Any] = {"age": _age(a["edad"], w)}
        if "discapacidad_pct" in a:
            asc["disability_pct"] = _num(a["discapacidad_pct"], w)
        if "rentas" in a:
            asc["income"] = _num(a["rentas"], w)
        # pension_incapacidad_permanente_exenta: exempt income does not count towards the 8,000 limit (nothing to pass)
        ascendants.append(asc)
    if inp.get("aplica_minimo_ascendientes") is False:
        ascendants = []      # the ascendant's mínimo is claimed by the other spouse
    elif "aplica_minimo_ascendientes" in inp and inp["aplica_minimo_ascendientes"] is not True:
        raise AdapterError("mínimo: aplica_minimo_ascendientes must be true/false")

    return Call(api.minimo_personal_familiar, dict(
        year=case["year"], region=region, tributacion=trib, taxpayers=taxpayers, descendants=descendants,
        ascendants=ascendants, cohabiting_other_parent=cohabiting), xfail)


# --------------------------------------------------------------------------- irpf_annual: cuotas íntegras from bases
def _cuotas(case: dict) -> Call:
    inp = dict(case["inputs"])
    _take(inp, {"region", "base_liquidable_general", "base_liquidable_ahorro", "minimo_personal_familiar"}, where="cuotas íntegras")
    region, xfail = _region(inp["region"], case.get("expected") or {}, case["year"])
    if region == "vc":
        raise Unsupported("VC cuotas without the art. 64 specialty need the autonomic mínimo, which this case does not state; not mapped")
    return Call(api.cuotas_integras, dict(
        year=case["year"], region=region, base_liquidable_general=_num(inp["base_liquidable_general"], "bg"),
        base_liquidable_ahorro=_num(inp["base_liquidable_ahorro"], "ba"), minimo_estatal=_num(inp["minimo_personal_familiar"], "min"),
        # the source states ONE mínimo personal y familiar, used for both the state and the autonomic cuota
        **({} if region == "state_only" else {"minimo_autonomico": _num(inp["minimo_personal_familiar"], "min")})),
        xfail)


# --------------------------------------------------------------------------- irpf_annual: art. 32.3 cap
def _start_reduction(case: dict) -> Call:
    inp = dict(case["inputs"])
    _take(inp, {"region", "start_reduction", "rendimiento_neto_reducido_previo_gt", "sugerido_para_test"}, where="art. 32.3")
    if inp["start_reduction"] is not True:
        raise AdapterError("art. 32.3: start_reduction must be true")
    net = _num(inp["sugerido_para_test"], "sugerido_para_test")
    if net <= _num(inp["rendimiento_neto_reducido_previo_gt"], "gt"):
        raise AdapterError("art. 32.3: sugerido_para_test must exceed rendimiento_neto_reducido_previo_gt")
    region, xfail = _region(inp["region"], case.get("expected") or {}, case["year"])
    return Call(api.reduccion_32_3, dict(year=case["year"], rendimiento_neto_tras_32_1_y_32_2=net), xfail)


# --------------------------------------------------------------------------- irpf_annual: AEAT caso práctico EDS (cap. 7)
def _eds_caso_practico(case: dict) -> Call:
    inp = dict(case["inputs"])
    _take(inp, {"region", "modalidad", "actividad", "plantilla_empleados", "ingresos_registrados", "autoconsumo_a_precio_mercado",
                "gastos_registrados", "sueldo_conyuge_no_deducible", "existencias_iniciales", "existencias_finales",
                "ingresos_extraordinarios_venta_local_excluidos", "gastos_extraordinarios_venta_equipos_excluidos",
                "otras_rentas_no_exentas", "inicio_actividad_32_3", "reduccion_32_2_aplicable"}, where="EDS caso práctico")
    if inp["modalidad"] != "estimacion_directa_simplificada":
        raise AdapterError(f"EDS caso práctico: modalidad {inp['modalidad']!r} not mapped")
    region, xfail = _region(inp["region"], case.get("expected") or {}, case["year"])

    ing = inp["ingresos_registrados"]
    _only(ing, {"honorarios", "conferencias_y_publicaciones", "variacion_existencias_incremento"}, "ingresos_registrados")
    if _num(inp["existencias_finales"], "ex_f") - _num(inp["existencias_iniciales"], "ex_i") != _num(ing["variacion_existencias_incremento"], "var"):
        raise AdapterError("EDS caso práctico: variacion_existencias_incremento does not equal existencias_finales - existencias_iniciales")
    incomes = [{"amount": _num(v, f"ingresos.{k}"), "concept": k} for k, v in ing.items()]
    auto = inp["autoconsumo_a_precio_mercado"]
    _only(auto, {"radiografias", "precio_unitario"}, "autoconsumo")
    incomes.append({"amount": _num(auto["radiografias"], "n") * _num(auto["precio_unitario"], "p"), "concept": "autoconsumo"})

    gastos = dict(inp["gastos_registrados"])
    not_deductible = _num(inp["sueldo_conyuge_no_deducible"], "sueldo_conyuge")   # part of sueldos_y_salarios (AEAT note 4)
    expenses = []
    for k, v in gastos.items():
        amt = _num(v, f"gastos.{k}")
        if k == "sueldos_y_salarios":
            amt -= not_deductible
        expenses.append({"amount": amt, "kind": "reta" if k == "reta_titular" else "general", "concept": k})
    # Extraordinary items are patrimonial gains/losses (sale of the office / X-ray equipment): outside the activity net income.
    for k in ("ingresos_extraordinarios_venta_local_excluidos", "gastos_extraordinarios_venta_equipos_excluidos"):
        _num(inp[k], k)

    opts: dict[str, Any] = {"other_general_income": _num(inp["otras_rentas_no_exentas"], "otras_rentas")}
    if inp["inicio_actividad_32_3"] is True:
        opts["start_reduction"] = True
    elif inp["inicio_actividad_32_3"] is not False:
        raise AdapterError("inicio_actividad_32_3 must be true/false")
    if inp["reduccion_32_2_aplicable"] is True:
        opts["reduction_32_2"] = "dependent"
    elif inp["reduccion_32_2_aplicable"] is not False:
        raise AdapterError("reduccion_32_2_aplicable must be true/false")
    # plantilla_empleados / actividad: descriptive context of the source, no engine input.
    return Call(api.irpf_annual, dict(year=case["year"], incomes=incomes, expenses=expenses, options=opts, region=region), xfail)


# --------------------------------------------------------------------------- irpf_annual dispatcher
def _irpf(case: dict) -> Call:
    keys = set(case["inputs"])
    if "tributacion" in keys:
        return _minimo(case)
    if "ingresos_registrados" in keys:
        return _eds_caso_practico(case)
    if "sugerido_para_test" in keys:
        return _start_reduction(case)
    if "anualidades_alimentos_hijos_decision_judicial" in keys:
        raise Unsupported("art. 64 LIRPF (anualidades por alimentos a los hijos: escalas separadas + incremento del mínimo) is not implemented "
                          "and its constants are not in data/rules")
    if "base_imponible_general" in keys:
        raise Unsupported("reducciones de la base imponible (arts. 51-54 LIRPF: planes de pensiones, patrimonio protegido, límites "
                          "proporcionales) are not implemented and their limits are not in data/rules")
    if "actividad_artistica_grupo_869" in keys:
        raise Unsupported("reducción 2025 por actividades artísticas (media de 3 años, 130 %, tope) is not implemented and not in data/rules")
    if {"base_liquidable_general", "minimo_personal_familiar"} <= keys:
        return _cuotas(case)
    raise AdapterError(f"irpf_annual: input shape not recognised: {sorted(keys)}")


ADAPTERS: dict[str, Callable[[dict], Call]] = {
    "irpf_annual": _irpf,
    "modelo_130": _modelo_130,
    "reta_cuota": _reta_cuota,
}


def adapt(case: dict) -> Call:
    tool = case.get("tool")
    if tool not in ADAPTERS:
        raise Unsupported(f"no adapter for tool {tool!r} (known: {sorted(ADAPTERS)})")
    call = ADAPTERS[tool](case)
    call.kwargs.setdefault("year", case.get("year"))
    return call
