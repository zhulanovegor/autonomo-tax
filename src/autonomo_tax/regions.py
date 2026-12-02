"""Region handling: the 15 common-regime communities (data/rules/regions.yaml, docs/CONTRACT.md section 8).

There is NO default region. The region comes from the profile (`region:`) or the call; when it is missing, unknown or out of
scope the engine raises RegionError (a RuleError, so the MCP server turns it into a clear {"error": ...} answer).
"""
from __future__ import annotations

import unicodedata
from typing import Any

import yaml

from . import rules

STATE_ONLY = "state_only"   # compute only the state part of the IRPF (no regional rules involved)

# Fallback if regions.yaml is not found anywhere (code -> (name, indirect_tax)).
_BUILTIN = {
    "an": ("Andalucía", "iva"), "ar": ("Aragón", "iva"), "as": ("Principado de Asturias", "iva"), "ib": ("Illes Balears", "iva"),
    "cn": ("Canarias", "igic"), "cb": ("Cantabria", "iva"), "cl": ("Castilla y León", "iva"), "cm": ("Castilla-La Mancha", "iva"),
    "ct": ("Cataluña", "iva"), "ex": ("Extremadura", "iva"), "ga": ("Galicia", "iva"), "md": ("Comunidad de Madrid", "iva"),
    "mc": ("Región de Murcia", "iva"), "ri": ("La Rioja", "iva"), "vc": ("Comunitat Valenciana", "iva"),
}

_OUT_OF_SCOPE = {
    "País Vasco / Euskadi": (
        "País Vasco (Álava, Bizkaia, Gipuzkoa) has its own foral tax system (Concierto Económico): the IRPF scales, deductions and "
        "forms are set by each Diputación Foral, not by the LIRPF regional model this engine implements."),
    "Navarra": (
        "Navarra has its own foral tax system (Convenio Económico): IRPF and IVA rules and forms are set by the Hacienda Foral de "
        "Navarra, not by the LIRPF regional model this engine implements."),
    "Ceuta": (
        "Ceuta (and Melilla) are common-regime territories with a different system: state IRPF with a 60% bonificación of the cuota on "
        "local-source income and IPSI instead of IVA. This engine does not model that."),
    "Melilla": (
        "Melilla (and Ceuta) are common-regime territories with a different system: state IRPF with a 60% bonificación of the cuota on "
        "local-source income and IPSI instead of IVA. This engine does not model that."),
}
_OOS_ALIASES = {
    "pv": "País Vasco / Euskadi", "pais vasco": "País Vasco / Euskadi", "euskadi": "País Vasco / Euskadi",
    "alava": "País Vasco / Euskadi", "araba": "País Vasco / Euskadi", "bizkaia": "País Vasco / Euskadi", "vizcaya": "País Vasco / Euskadi",
    "gipuzkoa": "País Vasco / Euskadi", "guipuzcoa": "País Vasco / Euskadi", "basque country": "País Vasco / Euskadi",
    "na": "Navarra", "nc": "Navarra", "nav": "Navarra", "navarra": "Navarra", "navarre": "Navarra",
    "ce": "Ceuta", "ceuta": "Ceuta", "ml": "Melilla", "me": "Melilla", "melilla": "Melilla",
}


class RegionError(rules.RuleError):
    """Region missing, unknown, out of scope, or without rules for the requested year."""


def _fold(s: Any) -> str:
    s = unicodedata.normalize("NFKD", str(s).strip().lower())
    return "".join(c for c in s if not unicodedata.combining(c)).replace("-", " ").replace("_", " ")


def load_regions() -> dict[str, dict]:
    """code -> {name, boe_id, indirect_tax}. Looks in <rules dir>/regions.yaml, then the packaged data/rules/regions.yaml, then built-ins."""
    for root in (rules.rules_dir(), rules.DEFAULT_RULES_DIR):
        f = root / "regions.yaml"
        if f.is_file():
            try:
                doc = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
            except yaml.YAMLError:
                continue
            reg = doc.get("regions") if isinstance(doc, dict) else None
            if isinstance(reg, dict) and reg:
                return {str(k).lower(): dict(v or {}) for k, v in reg.items()}
    return {c: {"name": n, "boe_id": None, "indirect_tax": t} for c, (n, t) in _BUILTIN.items()}


def valid_codes() -> list[str]:
    return sorted(load_regions())


def resolve(region: str | None, *, allow_state_only: bool = True, what: str = "region") -> str:
    """Return the canonical lower-case code, or raise RegionError with an actionable message."""
    codes = valid_codes()
    listing = ", ".join(f"{c} ({load_regions()[c].get('name')})" for c in codes)
    if region is None or not str(region).strip():
        raise RegionError(
            f"No {what} given. Set `region: <code>` in ~/.config/autonomo-tax/profile.yaml or pass region=<code>. "
            f"Valid codes: {listing}" + (f"; or '{STATE_ONLY}' for the state part of the IRPF only." if allow_state_only else "."))
    key = _fold(region)
    if key == _fold(STATE_ONLY):
        if allow_state_only:
            return STATE_ONLY
        raise RegionError(f"region='{STATE_ONLY}' is only valid for irpf_annual (state part only); this calculation needs a real region. Valid codes: {listing}.")
    if key in _OOS_ALIASES:
        name = _OOS_ALIASES[key]
        raise RegionError(f"Region '{region}' is out of scope: {_OUT_OF_SCOPE[name]} Supported regions: {listing}.")
    regs = load_regions()
    if key in regs:
        return key
    for c, d in regs.items():
        if _fold(d.get("name", "")) == key:
            return c
    raise RegionError(f"Unknown region '{region}'. Valid codes: {listing}" + (f"; or '{STATE_ONLY}'." if allow_state_only else "."))


def name_of(code: str) -> str:
    return str(load_regions().get(code, {}).get("name", code))


def indirect_tax(code: str) -> str:
    return str(load_regions().get(code, {}).get("indirect_tax", "iva")).lower()


def has_rules(code: str, year: int) -> bool:
    prefix = f"irpf.{code}."
    return any(k.startswith(prefix) for k in rules.load_year(year))


def require_rules(code: str, year: int) -> None:
    """Valid region but no data/rules/<year>/irpf_<code>.yaml (or it defines nothing) -> clear error."""
    if code == STATE_ONLY or not rules.load_year(year) or has_rules(code, year):
        return   # (a year with no rule files at all is reported by rules.get)
    raise RegionError(
        f"Region '{code}' ({name_of(code)}) is valid but has no IRPF rules for {year}: "
        f"{rules.rules_dir()}/{year}/irpf_{code}.yaml is missing or empty. Regional rules for this region/year have not been added yet. "
        f"Use region='{STATE_ONLY}' to compute the state part only (the autonomic part will be missing), or contribute the file "
        f"(docs/CONTRACT.md sections 3, 8).")
