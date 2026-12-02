"""propose -> check -> accept / reject on a TEMPORARY git clone (never the real repo)."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.skipif(
    bool(os.environ.get("IRPF_SKIP_FLOW_TEST")),
    reason="nested run inside check_proposal/accept_update: the flow test would recurse",
)


def sh(cwd, *args, env=None, check=False):
    e = dict(os.environ)
    e.update({"VERIFY_RULES_ARGS": "--offline", "IRPF_SKIP_FLOW_TEST": "1", **(env or {})})
    cp = subprocess.run(list(args), cwd=cwd, capture_output=True, text=True, env=e)
    if check:
        assert cp.returncode == 0, f"{args} failed:\n{cp.stdout}\n{cp.stderr}"
    return cp


def git(cwd, *a, check=True):
    return sh(cwd, "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *a, check=check)


def snapshot_real_repo():
    return (
        git(REPO, "worktree", "list").stdout,
        git(REPO, "branch", "--list").stdout,
        git(REPO, "rev-parse", "HEAD").stdout,
    )


@pytest.fixture(scope="module")
def clone(tmp_path_factory):
    before = snapshot_real_repo()
    base = tmp_path_factory.mktemp("flow")
    repo = base / "irpf"
    git(base, "clone", "-q", "--local", str(REPO), str(repo))
    git(repo, "remote", "remove", "origin")  # nothing can ever be pushed anywhere
    # tools/ may not be committed yet in the real repo: copy the working-tree version into the clone's main
    shutil.copytree(REPO / "tools", repo / "tools", dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    git(repo, "add", "-A", "tools")
    git(repo, "commit", "-q", "--allow-empty", "-m", "tools for test")
    yield repo
    assert snapshot_real_repo() == before, "the real repo was modified by the flow test"


def propose(repo, date):
    cp = sh(repo, "tools/propose_branch.sh", date, check=True)
    wt = Path(cp.stdout.strip().splitlines()[-1])
    assert wt == (repo.parent / "irpf-proposals" / date).resolve() or wt.samefile(repo.parent / "irpf-proposals" / date)
    return wt


def edit_and_commit(wt, rel, old, new, msg):
    p = wt / rel
    s = p.read_text(encoding="utf-8")
    assert old in s
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    git(wt, "commit", "-q", "-am", msg)


def test_propose_check_reject_accept(clone):
    repo = clone
    main_head = git(repo, "rev-parse", "main").stdout.strip()

    # --- propose guards
    wt_bad = propose(repo, "2026-12-04")
    assert git(repo, "branch", "--list", "rules-update/2026-12-04").stdout.strip()
    again = sh(repo, "tools/propose_branch.sh", "2026-12-04")
    assert again.returncode != 0 and "already exists" in again.stderr
    assert sh(repo, "tools/propose_branch.sh", "not-a-date").returncode == 2
    (repo / "pyproject.toml").write_text((repo / "pyproject.toml").read_text() + "\n# dirty\n")
    dirty = sh(repo, "tools/propose_branch.sh", "2026-12-05")
    assert dirty.returncode != 0 and "uncommitted" in dirty.stderr
    git(repo, "checkout", "-q", "--", "pyproject.toml")

    # --- bad proposal: quote no longer matches the source -> check fails, accept refuses, main untouched
    edit_and_commit(wt_bad, "data/rules/2026/iva.yaml", "super_reduced: 0.04", "super_reduced: 0.05", "bad: change a rate")
    chk = sh(wt_bad.parent.parent / "irpf", "tools/check_proposal.sh", "rules-update/2026-12-04")
    assert chk.returncode != 0
    report = (wt_bad / "PROPOSAL_CHECKS.md").read_text()
    assert "FAIL" in report and "iva.rates" in report and "[number]" in report + chk.stdout
    acc = sh(repo, "tools/accept_update.sh", "rules-update/2026-12-04")
    assert acc.returncode != 0 and "REFUSED" in acc.stderr
    assert git(repo, "rev-parse", "main").stdout.strip() == main_head
    rej = sh(repo, "tools/reject_update.sh", "rules-update/2026-12-04", check=True)
    assert not wt_bad.exists()
    assert not git(repo, "branch", "--list", "rules-update/2026-12-04").stdout.strip()

    # --- uncommitted work in the worktree is refused too
    wt_u = propose(repo, "2026-12-06")
    (wt_u / "scratch.txt").write_text("x")
    u = sh(repo, "tools/check_proposal.sh", "rules-update/2026-12-06")
    assert u.returncode != 0 and "uncommitted" in u.stdout
    sh(repo, "tools/reject_update.sh", "rules-update/2026-12-06", check=True)

    # --- good proposal: trivial, sourced-neutral change (extra key on one param)
    wt = propose(repo, "2026-12-03")
    edit_and_commit(wt, "data/rules/2026/iva.yaml", "    status: in_force\n",
                    "    status: in_force\n    note_flow_test: trivial change\n", "proposal: trivial change")
    chk = sh(repo, "tools/check_proposal.sh", "rules-update/2026-12-03")
    assert chk.returncode == 0, chk.stdout + chk.stderr
    report = (wt / "PROPOSAL_CHECKS.md").read_text()
    assert "Overall: **PASS**" in report and "2026:iva.rates" in report

    acc = sh(repo, "tools/accept_update.sh", "rules-update/2026-12-03")
    assert acc.returncode == 0, acc.stdout + acc.stderr
    assert "ACCEPTED" in acc.stdout
    body = git(repo, "log", "-1", "--format=%B").stdout
    assert "2026:iva.rates" in body and "rules-update/2026-12-03" in body
    assert len(git(repo, "log", "-1", "--format=%P").stdout.split()) == 2  # a real --no-ff merge commit
    assert "note_flow_test" in (repo / "data/rules/2026/iva.yaml").read_text()
    assert not wt.exists()
    assert not git(repo, "branch", "--list", "rules-update/*").stdout.strip()
    assert (repo / "dist").is_dir() and any((repo / "dist").iterdir()), "cowork plugin was not built"
    assert git(repo, "status", "--porcelain", "--untracked-files=no").stdout.strip() == ""
