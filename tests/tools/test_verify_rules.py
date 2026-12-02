"""verify_rules.py (offline) on real data and on tampered copies; personal-data scanner."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "verify_rules.py"
SCAN = REPO / "tools" / "scan_personal_data.py"


def run_verify(*args, rules: Path | None = None):
    cmd = [sys.executable, str(TOOL), "--offline", "--root", str(REPO), "--rules", str(rules or REPO / "data/rules"), *args]
    return subprocess.run(cmd, capture_output=True, text=True, cwd=REPO)


@pytest.fixture
def rules_copy(tmp_path):
    dst = tmp_path / "rules"
    shutil.copytree(REPO / "data" / "rules", dst)
    return dst


def edit_text(path: Path, old: str, new: str):
    s = path.read_text(encoding="utf-8")
    assert old in s, f"{old!r} not in {path}"
    path.write_text(s.replace(old, new, 1), encoding="utf-8")


def edit_param(path: Path, pid: str, fn):
    d = yaml.safe_load(path.read_text(encoding="utf-8"))
    fn(d["params"][pid])
    path.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")


def test_real_data_offline_passes(tmp_path):
    out = tmp_path / "r.json"
    r = run_verify("--json", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    doc = json.loads(out.read_text())
    assert doc["ok"] and doc["failed"] == 0 and doc["checked"] >= 100
    assert "OK" in r.stdout.splitlines()[-1]


def test_tampered_bracket_rate_fails(rules_copy):
    edit_text(rules_copy / "2026" / "irpf_state.yaml", "rate: 0.12\n", "rate: 0.137\n")
    r = run_verify(rules=rules_copy)
    assert r.returncode == 1
    assert "irpf.state.general_scale" in r.stdout
    assert "[number]" in r.stdout and "0.137" in r.stdout
    assert "value[1].rate" in r.stdout  # points at the changed bracket


def test_tampered_quote_fails_with_diagnosis(rules_copy):
    f = rules_copy / "2026" / "irpf_state.yaml"
    d = yaml.safe_load(f.read_text(encoding="utf-8"))
    q = d["params"]["irpf.state.general_scale"]["source"]["quote"]
    assert "12.450" in q or "9,5" in q or q
    edit_param(f, "irpf.state.general_scale", lambda p: p["source"].update(quote=p["source"]["quote"].replace("de", "DE", 1)))
    r = run_verify(rules=rules_copy)
    assert r.returncode == 1
    assert "irpf.state.general_scale" in r.stdout and "[quote]" in r.stdout
    assert "quote not in source" in r.stdout and "matches" in r.stdout  # clear diagnosis of where it diverges


def test_whitespace_variants_in_quote_are_accepted(rules_copy):
    f = rules_copy / "2026" / "irpf_state.yaml"
    edit_param(f, "irpf.state.general_scale",
               lambda p: p["source"].update(quote=p["source"]["quote"].replace(" ", " \n ", 2)))
    assert run_verify(rules=rules_copy).returncode == 0


def test_null_value_requires_unknown_and_todo(rules_copy):
    f = rules_copy / "2026" / "iva.yaml"
    edit_param(f, "iva.rates", lambda p: p.update(value=None))
    r = run_verify(rules=rules_copy)
    assert r.returncode == 1
    assert "[null]" in r.stdout and "iva.rates" in r.stdout


def test_pending_without_fallback_fails(rules_copy):
    f = rules_copy / "2026" / "activity.yaml"
    edit_param(f, "activity.eds.difficult_expenses_pct", lambda p: p.pop("fallback_value"))
    r = run_verify(rules=rules_copy)
    assert r.returncode == 1
    assert "[pending]" in r.stdout and "fallback_value" in r.stdout


def test_missing_required_field_fails(rules_copy):
    f = rules_copy / "2026" / "iva.yaml"
    edit_param(f, "iva.rates", lambda p: p.pop("effective_from"))
    r = run_verify(rules=rules_copy)
    assert r.returncode == 1 and "missing field 'effective_from'" in r.stdout


def test_missing_snapshot_file_fails(rules_copy):
    f = rules_copy / "2026" / "iva.yaml"
    edit_param(f, "iva.rates", lambda p: p["source"].update(file="sources/boe/does-not-exist.txt"))
    r = run_verify(rules=rules_copy)
    assert r.returncode == 1 and "source.file missing" in r.stdout


def test_only_changed_vs_ref(tmp_path):
    """Works on a tiny temporary git repo: only the edited param is checked."""
    repo = tmp_path / "r"
    shutil.copytree(REPO / "data", repo / "data")
    shutil.copytree(REPO / "sources", repo / "sources")
    g = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                                  check=True, capture_output=True, text=True)
    g("init", "-q", "-b", "main")
    g("add", "-A")
    g("commit", "-q", "-m", "base")
    edit_text(repo / "data/rules/2026/irpf_state.yaml", "rate: 0.12\n", "rate: 0.137\n")
    cmd = [sys.executable, str(TOOL), "--offline", "--root", str(repo), "--rules", str(repo / "data/rules"),
           "--only-changed-vs", "main"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 1
    assert "1 changed param(s)" in r.stdout and "irpf.state.general_scale" in r.stdout
    ids = subprocess.run(cmd + ["--list-changed"], capture_output=True, text=True).stdout.split()
    assert ids == ["2026:irpf.state.general_scale"]
    g("checkout", "-q", "--", "data")
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0 and "0 changed param(s)" in r.stdout


# ------------------------------------------------------------------ number / text helpers
def test_number_formats():
    sys.path.insert(0, str(REPO / "tools"))
    import verify_rules as v

    pool = v.numbers_in("hasta 12.450,00 euros; el 9,50 por ciento; 1.100 euros; el 5 por 100; doce meses; 0,095")
    assert v.number_matches(12450, pool) and v.number_matches(0.095, pool) and v.number_matches(1100, pool)
    assert v.number_matches(0.05, pool) and v.number_matches(12, pool)
    assert not v.number_matches(0.123, pool) and not v.number_matches(12451, pool)
    assert v.norm("a b c \n d") == "a b c d"


# ------------------------------------------------------------------ personal-data scan
def scan(root: Path, *extra, home: Path | None = None):
    import os

    env = dict(os.environ)
    if home:
        env["HOME"] = str(home)
    return subprocess.run([sys.executable, str(SCAN), "--root", str(root), *extra], capture_output=True, text=True, env=env)


@pytest.fixture
def tiny_repo(tmp_path):
    repo = tmp_path / "t"
    repo.mkdir()
    g = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True,
                                  capture_output=True)
    g("init", "-q", "-b", "main")
    (repo / "a.txt").write_text("hello\n")
    g("add", "-A")
    g("commit", "-q", "-m", "x")
    return repo


# Fake identifiers are assembled at runtime so this file itself never matches the scanner.
_J = "".join
_NIE = _J(["X", "1234567", "L"])
_IBAN = _J(["ES91", "2100", "0418", "4502", "0005", "1332"])
_IBAN_SP = " ".join(["ES91", "2100", "0418", "4502", "0005", "1332"])
_CCC = " ".join(["2100", "0418", "45", _J(["0200", "051332"])])


@pytest.mark.parametrize("text,name", [
    ("nie " + _NIE + " here", "NIE-like"),
    ("iban " + _IBAN, "IBAN-like"),
    ("iban " + _IBAN_SP, "IBAN-like"),
    ("ccc " + _CCC, "CCC 4-4-2-10"),
])
def test_scan_detects_patterns(tiny_repo, tmp_path, text, name):
    (tiny_repo / "b.txt").write_text(text + "\n")
    r = scan(tiny_repo, "--all", home=tmp_path / "h")
    assert r.returncode == 1 and name in r.stdout, r.stdout
    assert _NIE not in r.stdout and _J(["0005", "1332"]) not in r.stdout  # never echo the data


def test_scan_clean_and_private_strings(tiny_repo, tmp_path):
    (tiny_repo / "b.txt").write_text("BOE-A-2006-20764 art. 63 12.450,00 EUR\n")
    home = tmp_path / "h"
    assert scan(tiny_repo, "--all", home=home).returncode == 0
    (home / ".config" / "autonomo-tax").mkdir(parents=True)
    (home / ".config" / "autonomo-tax" / "private-strings.txt").write_text("# comment\nCalle Inventada 7\n")
    (tiny_repo / "c.txt").write_text("vivo en calle inventada 7, Valencia\n")
    r = scan(tiny_repo, "--all", home=home)
    assert r.returncode == 1 and "private-string" in r.stdout and "inventada" not in r.stdout.lower()


def test_strict_numbers_catches_number_only_in_long_source_text(rules_copy):
    """0.05 happens to occur somewhere in the article text; only a quote match proves the number."""
    edit_text(rules_copy / "2026" / "iva.yaml", "super_reduced: 0.04", "super_reduced: 0.05")
    assert run_verify("--strict-numbers", rules=rules_copy).returncode == 1
    r = run_verify("--strict-numbers", rules=rules_copy)
    assert "iva.rates" in r.stdout and "not in any quote" in r.stdout
