"""Personal KB overlay (docs/CONTRACT.md section 9): <personal>/kb on top of kb/, personal wins on same id, results marked source=personal."""
import textwrap

import pytest

from autonomo_tax import api, kb


@pytest.fixture
def overlay(tmp_path, monkeypatch):
    pdir = tmp_path / "personal"
    (pdir / "kb" / "topics").mkdir(parents=True)
    monkeypatch.setenv("AUTONOMO_TAX_PERSONAL_DIR", str(pdir))
    kb.clear_cache()
    return pdir / "kb"


def _write_deductions(root, text):
    (root / "deductions.yaml").write_text(textwrap.dedent(text), encoding="utf-8")
    kb.clear_cache()


def test_without_overlay_nothing_is_marked_personal(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTONOMO_TAX_PERSONAL_DIR", str(tmp_path / "does-not-exist"))
    kb.clear_cache()
    assert kb.search("gym") and all(h.get("source") != "personal" for h in kb.search("gym"))
    assert "source" not in api.check_expense("gym")["result"]


def test_default_personal_dir_follows_the_profile_location(tmp_path, monkeypatch):
    monkeypatch.delenv("AUTONOMO_TAX_PERSONAL_DIR", raising=False)
    monkeypatch.setenv("AUTONOMO_TAX_PROFILE", str(tmp_path / "cfg" / "profile.yaml"))
    assert kb.personal_kb_dir() == tmp_path / "cfg" / "personal" / "kb"
    monkeypatch.delenv("AUTONOMO_TAX_PROFILE")
    assert str(kb.personal_kb_dir()).endswith("/.config/autonomo-tax/personal/kb")


def test_env_overrides_personal_dir(overlay, tmp_path):
    assert kb.personal_kb_dir() == overlay


def test_personal_deduction_overrides_same_id(overlay):
    public = api.check_expense("gym")["result"]
    assert public["id"] == "gym"
    _write_deductions(overlay, """
        - id: gym
          item_es: gimnasio personal
          item_ru: спортзал (моя ситуация)
          verdict: partial
          share: 0.5
          conditions: ["my own conditions"]
    """)
    out = api.check_expense("gym")
    assert out["result"]["id"] == "gym" and out["result"]["source"] == "personal"
    assert out["result"]["verdict"] == "partial" and out["result"]["conditions"] == ["my own conditions"]
    assert sum(1 for h in kb.search("gym") if h["id"] == "gym") == 1      # replaced, not duplicated


def test_personal_deduction_added_and_marked(overlay):
    _write_deductions(overlay, """
        - id: zxqpersonal
          item_es: abono transporte zxqpersonal
          item_ru: проездной zxqpersonal
          verdict: yes
          share: 1.0
    """)
    hits = kb.search("zxqpersonal")
    assert [h["id"] for h in hits] == ["zxqpersonal"] and hits[0]["source"] == "personal"
    assert api.search_kb("zxqpersonal")["result"]["hits"][0]["source"] == "personal"
    # public entries still there and unmarked
    assert api.check_expense("software")["result"]["id"] == "software" and "source" not in api.check_expense("software")["result"]


def test_personal_topics_added_and_override(overlay):
    (overlay / "topics" / "mi-situacion.md").write_text("# Mi situacion zxqtopic\n\nNota privada zxqtopic.\n", encoding="utf-8")
    (overlay / "topics" / "tarifa-plana.md").write_text("# Tarifa plana (mia)\n\nTexto personal sobre la tarifa plana.\n", encoding="utf-8")
    kb.clear_cache()
    hits = kb.search("zxqtopic")
    assert hits and hits[0]["type"] == "topic" and hits[0]["id"] == "mi-situacion" and hits[0]["source"] == "personal"
    plana = [h for h in kb.search("tarifa plana") if h["id"] == "tarifa-plana"]
    assert len(plana) == 1 and plana[0]["source"] == "personal" and plana[0]["title"] == "Tarifa plana (mia)"
    assert {d.id for d in kb.docs() if d.kind == "topic"} >= {"iva-non-eu", "tarifa-plana", "mi-situacion"}


def test_broken_personal_yaml_degrades_to_public_kb(overlay):
    (overlay / "deductions.yaml").write_text("{ not: [valid", encoding="utf-8")
    kb.clear_cache()
    assert api.check_expense("gym")["result"]["id"] == "gym"
