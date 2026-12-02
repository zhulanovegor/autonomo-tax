from __future__ import annotations

import dataclasses
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from .. import regions, rules


def r2(x: float) -> float:
    """Round half up to cents (AEAT rounds amounts to 2 decimals)."""
    return float(Decimal(repr(float(x))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def apply_scale(base: float, scale: list[dict]) -> float:
    """Progressive scale: brackets [{up_to, rate}], up_to None = no limit. Unrounded."""
    if base <= 0:
        return 0.0
    tax, lower = 0.0, 0.0
    for b in scale:
        upper = b.get("up_to")
        top = base if upper is None else min(base, float(upper))
        if top > lower:
            tax += (top - lower) * float(b["rate"])
        if upper is None or base <= float(upper):
            break
        lower = float(upper)
    return tax


def marginal_rate(base: float, scale: list[dict]) -> float:
    for b in scale:
        if b.get("up_to") is None or base <= float(b["up_to"]):
            return float(b["rate"])
    return float(scale[-1]["rate"])


def source_of(p: rules.Param) -> dict:
    s = dict(p.source or {})
    out = {
        "param_id": p.id,
        "year": p.year,
        "url": s.get("url"),
        "article": s.get("article"),
        "quote": s.get("quote"),
        "status": p.status,
    }
    for k in ("boe_id", "doc"):
        if s.get(k):
            out[k] = s[k]
    return rules._jsonable(out)


class Ctx:
    """Collects breakdown lines, warnings and sources while a calculation runs."""

    def __init__(self, year: int, region: str | None = None, allow_unverified: bool = False, use_fallback: bool = False):
        self.year = int(year)
        # region is validated against data/rules/regions.yaml; None is allowed only for calculations that do not depend on it
        self.region = regions.resolve(region) if region is not None else None
        self.allow_unverified = allow_unverified
        self.use_fallback = use_fallback
        self.breakdown: list[dict] = []
        self.warnings: list[str] = []
        self._used: dict[str, rules.Param] = {}

    # ---- rules access
    def param(self, pid: str) -> rules.Param:
        p = rules.get(pid, self.year, self.region, self.allow_unverified)
        if p.status == "pending_convalidation":
            fb = p.extra.get("fallback_value")
            if self.use_fallback and fb is not None:
                self.warn(f"{pid} ({self.year}): status pending_convalidation; use_fallback=True -> using fallback_value {fb!r} "
                          f"instead of {p.value!r} (assumes the RDL is NOT convalidated).")
                p = dataclasses.replace(p, value=fb, status="fallback_value")
            else:
                hint = f" fallback_value {fb!r} available via use_fallback=True." if fb is not None else ""
                self.warn(f"{pid} ({self.year}): status pending_convalidation (RDL not yet convalidated by Congreso); "
                          f"value {p.value!r} used by default, result may change.{hint}")
        self._used[pid] = p
        if p.status in rules.REFUSED_STATUSES:
            self.warn(f"{pid}: UNVERIFIED rule used (status={p.status}).")
        return p

    def p(self, pid: str) -> Any:
        v = self.param(pid).value
        if v is None:
            raise rules.RuleUnverified(f"{pid} ({self.year}) has a null value")
        return v

    def p_opt(self, pid: str, default: Any = None) -> Any:
        try:
            return self.p(pid)
        except rules.RuleError as e:
            self.warn(f"optional rule unavailable: {e}")
            return default

    def rid(self, suffix: str) -> str:
        if self.region is None:
            raise regions.RegionError("region is required for regional IRPF rules (set it in the profile or pass region=...)")
        return f"irpf.{self.region}.{suffix}"

    # ---- output
    def warn(self, msg: str) -> None:
        if msg not in self.warnings:
            self.warnings.append(msg)

    def step(self, key: str, label: str, value: Any, params: list[str] | tuple = (), note: str | None = None, **extra) -> Any:
        line = {"step": key, "label": label, "value": value, "params": list(params)}
        if note:
            line["note"] = note
        line.update(extra)
        self.breakdown.append(line)
        return value

    @property
    def sources(self) -> list[dict]:
        return [source_of(p) for p in self._used.values()]

    def out(self, result: Any) -> dict:
        return {
            "year": self.year,
            "region": self.region,
            "result": result,
            "breakdown": self.breakdown,
            "sources": self.sources,
            "warnings": self.warnings,
        }


def to_amount_list(x: Any, key: str = "amount") -> list[dict]:
    """Normalise number | list[number|dict] into list of dicts with `amount`."""
    if x is None:
        return []
    if isinstance(x, (int, float)):
        return [{key: float(x)}]
    if isinstance(x, dict):
        return [x]
    out = []
    for it in x:
        out.append({key: float(it)} if isinstance(it, (int, float)) else dict(it))
    return out
