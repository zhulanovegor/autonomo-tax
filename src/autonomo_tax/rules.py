"""Rule loader: data/rules/<year>/*.yaml -> Param objects (value + full metadata).

Root is configurable with env AUTONOMO_TAX_RULES_DIR (default: <repo>/data/rules).
Rule file format: docs/CONTRACT.md section 3.
"""
from __future__ import annotations

import datetime as _dt
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RULES_DIR = REPO_ROOT / "data" / "rules"

USABLE_STATUSES = {"in_force", "pending_convalidation"}
REFUSED_STATUSES = {"announced", "unknown"}


class RuleError(Exception):
    """Base class for rule lookup problems."""


class RuleNotFound(RuleError):
    pass


class RuleUnverified(RuleError):
    pass


@dataclass(frozen=True)
class Param:
    id: str
    year: int
    value: Any
    unit: str | None = None
    source: dict = field(default_factory=dict)
    effective_from: Any = None
    effective_to: Any = None
    status: str | None = None
    verified: dict | None = None
    verified2: dict | None = None
    todo: str | None = None
    note: str | None = None
    area: str | None = None
    file: str | None = None
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return _jsonable(
            {
                "id": self.id,
                "year": self.year,
                "value": self.value,
                "unit": self.unit,
                "source": self.source,
                "effective_from": self.effective_from,
                "effective_to": self.effective_to,
                "status": self.status,
                "verified": self.verified,
                "verified2": self.verified2,
                "todo": self.todo,
                "note": self.note,
                "area": self.area,
                "file": self.file,
                **self.extra,
            }
        )


def _jsonable(o: Any) -> Any:
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (_dt.date, _dt.datetime)):
        return o.isoformat()
    return o


def rules_dir() -> Path:
    env = os.environ.get("AUTONOMO_TAX_RULES_DIR")
    return Path(env).expanduser() if env else DEFAULT_RULES_DIR


_cache: dict[tuple[str, int], dict[str, Param]] = {}


def _fix_verified(v: Any) -> Any:
    """YAML 1.1 parses an unquoted `on:` key as boolean True; map it back to "on"."""
    if isinstance(v, dict) and True in v:
        v = {("on" if k is True else k): x for k, x in v.items()}
    return v

_KNOWN = {
    "value", "unit", "source", "effective_from", "effective_to", "status",
    "verified", "verified2", "todo", "note",
}


def clear_cache() -> None:
    _cache.clear()


def available_years(root: Path | None = None) -> list[int]:
    root = root or rules_dir()
    if not root.is_dir():
        return []
    return sorted(int(p.name) for p in root.iterdir() if p.is_dir() and p.name.isdigit())


def load_year(year: int, root: Path | None = None) -> dict[str, Param]:
    root = root or rules_dir()
    key = (str(root), int(year))
    if key in _cache:
        return _cache[key]
    ydir = root / str(year)
    params: dict[str, Param] = {}
    if ydir.is_dir():
        for f in sorted(ydir.glob("*.yaml")):
            doc = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
            area = doc.get("area") or f.stem
            for pid, body in (doc.get("params") or {}).items():
                body = body if isinstance(body, dict) and "value" in body else {"value": body}
                extra = {k: v for k, v in body.items() if k not in _KNOWN}
                params[pid] = Param(
                    id=pid,
                    year=int(doc.get("year", year)),
                    value=body.get("value"),
                    unit=body.get("unit"),
                    source=body.get("source") or {},
                    effective_from=body.get("effective_from"),
                    effective_to=body.get("effective_to"),
                    status=body.get("status"),
                    verified=_fix_verified(body.get("verified")),
                    verified2=_fix_verified(body.get("verified2")),
                    todo=body.get("todo"),
                    note=body.get("note"),
                    area=area,
                    file=str(f),
                    extra=extra,
                )
    _cache[key] = params
    return params


def get(param_id: str, year: int, region: str | None = None, allow_unverified: bool = False) -> Param:
    """Return the parameter with its metadata.

    `region` is informational (used only in error messages); pass the full param id (`irpf.<code>.*`). Missing params
    raise RuleNotFound; status announced/unknown (or null value) raise
    RuleUnverified unless allow_unverified=True.
    """
    params = load_year(year)
    if not params:
        raise RuleNotFound(
            f"No rule files for year {year} under {rules_dir()} (looked for {year}/*.yaml)"
        )
    p = params.get(param_id)
    if p is None:
        near = sorted(k for k in params if k.split(".")[:2] == param_id.split(".")[:2])[:8]
        raise RuleNotFound(
            f"Parameter '{param_id}' not found for year {year} (region {region}). "
            f"Known neighbours: {near or 'none'}"
        )
    if not allow_unverified and (p.status in REFUSED_STATUSES or p.value is None or p.status is None):
        raise RuleUnverified(
            f"Parameter '{param_id}' ({year}) has status={p.status!r}, value={'null' if p.value is None else 'set'}"
            f"{'; todo: ' + p.todo if p.todo else ''}. Refusing to use it; pass allow_unverified=True to override."
        )
    return p


def value(param_id: str, year: int, region: str | None = None, allow_unverified: bool = False) -> Any:
    return get(param_id, year, region, allow_unverified).value


def all_params(year: int) -> dict[str, Param]:
    return dict(load_year(year))
