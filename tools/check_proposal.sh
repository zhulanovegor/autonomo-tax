#!/usr/bin/env bash
# Usage: tools/check_proposal.sh <branch>   (e.g. rules-update/2026-12-02)
# Runs in the proposal worktree: pytest, updater tests, verify_rules --only-changed-vs main, personal-data scan.
# Writes PROPOSAL_CHECKS.md in the worktree. Exit 0 only if everything passes.
# Env: VERIFY_RULES_ARGS  extra args for verify_rules.py (e.g. "--offline"; used by the tests).
set -uo pipefail
export IRPF_SKIP_FLOW_TEST=1   # the propose/check/accept self-test must not recurse into itself
[[ $# -eq 1 ]] || { echo "usage: $0 <branch>" >&2; exit 2; }
BRANCH="$1"
TOOLS="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(git -C "$TOOLS" rev-parse --show-toplevel)"
WT="$(git -C "$ROOT" worktree list --porcelain | awk -v b="refs/heads/$BRANCH" '/^worktree /{p=$2} $1=="branch" && $2==b {print p}')"
[[ -n "$WT" && -d "$WT" ]] || { echo "error: no worktree for branch $BRANCH (run tools/propose_branch.sh first)" >&2; exit 2; }
cd "$WT"
OUT="$WT/PROPOSAL_CHECKS.md"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
FAILED=0
declare -a ROWS=()

run_check() {  # name, command...
  local name="$1"; shift
  echo "== $name: $*"
  "$@" >"$TMP/$name.log" 2>&1; local rc=$?
  tail -n 25 "$TMP/$name.log"
  if [[ $rc -eq 0 ]]; then ROWS+=("| $name | PASS |"); else ROWS+=("| $name | **FAIL** (exit $rc) |"); FAILED=1; fi
  return 0
}

# 0. everything must be committed, otherwise what we check is not what gets merged
DIRTY="$(git status --porcelain | grep -v 'PROPOSAL_CHECKS.md$' || true)"
if [[ -n "$DIRTY" ]]; then
  echo "$DIRTY" >"$TMP/committed.log"; echo "== committed: uncommitted changes in worktree"; cat "$TMP/committed.log"
  ROWS+=("| all changes committed | **FAIL** (commit the proposal in the worktree first) |"); FAILED=1
else ROWS+=("| all changes committed | PASS |"); fi
AHEAD="$(git rev-list --count main..HEAD)"
if [[ "$AHEAD" -eq 0 ]]; then
  echo "== branch has no commits ahead of main" >"$TMP/ahead.log"; cat "$TMP/ahead.log"
  ROWS+=("| branch ahead of main | **FAIL** (0 commits) |"); FAILED=1
else ROWS+=("| branch ahead of main | PASS ($AHEAD commit(s)) |"); fi

run_check pytest uv run pytest -q
run_check updater-tests uv run pytest updater/tests -q
# the verifier is always run from the main checkout's tools/ (works even if tools/ is not on the branch)
# shellcheck disable=SC2086
run_check verify-rules uv run python "$TOOLS/verify_rules.py" --root "$WT" --rules "$WT/data/rules" --only-changed-vs main --strict-numbers ${VERIFY_RULES_ARGS:-} --json "$TMP/verify.json"
run_check personal-data uv run python "$TOOLS/scan_personal_data.py" --root "$WT" --all

CHANGED="$(uv run python "$TOOLS/verify_rules.py" --root "$WT" --rules "$WT/data/rules" --only-changed-vs main --list-changed 2>/dev/null || true)"
{
  echo "# Proposal checks: $BRANCH"
  echo
  echo "Generated $(date -u +%Y-%m-%dT%H:%M:%SZ) at commit $(git rev-parse --short HEAD)."
  echo
  echo "| Check | Result |"; echo "|---|---|"
  printf '%s\n' "${ROWS[@]}"
  echo
  echo "Overall: **$([[ $FAILED -eq 0 ]] && echo PASS || echo FAIL)**"
  echo
  echo "## Changed params (vs main)"; echo
  if [[ -n "$CHANGED" ]]; then echo "$CHANGED" | sed 's/^/- /'; else echo "(none)"; fi
  for n in pytest updater-tests verify-rules personal-data; do
    echo; echo "## $n (last lines)"; echo; echo '```'; tail -n 25 "$TMP/$n.log" 2>/dev/null; echo '```'
  done
} >"$OUT"

echo
echo "Wrote $OUT"
if [[ $FAILED -eq 0 ]]; then echo "CHECK PASSED: $BRANCH"; else echo "CHECK FAILED: $BRANCH" >&2; fi
exit $FAILED
