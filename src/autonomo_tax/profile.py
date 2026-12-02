"""User profile: ~/.config/autonomo-tax/profile.yaml (override: env AUTONOMO_TAX_PROFILE). Never committed."""
from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Any

import yaml

from .rules import _jsonable


def profile_path() -> Path:
    env = os.environ.get("AUTONOMO_TAX_PROFILE")
    return Path(env).expanduser() if env else Path.home() / ".config" / "autonomo-tax" / "profile.yaml"


def deep_merge(base: dict, override: dict | None) -> dict:
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_profile(override: dict | None = None) -> dict[str, Any]:
    """Profile from disk (if present) deep-merged with per-call overrides."""
    base: dict = {}
    p = profile_path()
    try:
        if p.is_file():
            base = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        base = {}
    return deep_merge(base, override)


def as_date(v: Any):
    import datetime as dt

    if v is None:
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    return dt.date.fromisoformat(str(v))


__all__ = ["load_profile", "profile_path", "deep_merge", "as_date", "_jsonable"]
