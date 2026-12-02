from pathlib import Path

import pytest

from autonomo_tax import kb, rules

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def _fixture_env(request, monkeypatch, tmp_path):
    """Point the engine at fake fixture rules/KB, and at a non-existent profile, for every test."""
    if request.node.get_closest_marker("real_rules"):
        monkeypatch.delenv("AUTONOMO_TAX_RULES_DIR", raising=False)
        monkeypatch.delenv("AUTONOMO_TAX_KB_DIR", raising=False)
    else:
        monkeypatch.setenv("AUTONOMO_TAX_RULES_DIR", str(FIX / "rules"))
        monkeypatch.setenv("AUTONOMO_TAX_KB_DIR", str(FIX / "kb"))
    monkeypatch.setenv("AUTONOMO_TAX_PROFILE", str(tmp_path / "no-profile.yaml"))
    rules.clear_cache()
    kb.clear_cache()
    yield
    rules.clear_cache()
    kb.clear_cache()
