#!/usr/bin/env bash
# Usage: tools/accept_update.sh <branch>   (e.g. rules-update/2026-12-02)
# Refuses unless check_proposal.sh passes. Then, on main: merge --no-ff (message lists changed param ids),
# re-run tests on the merged tree, move PROPOSAL.md / PROPOSAL_CHECKS.md into docs/proposals/<date>/, bump the plugin patch
# version, commit (one merge commit), rebuild the Cowork plugin, remove the worktree and delete the branch, and finally
# `git push origin main` ONLY if a remote named origin exists (that push publishes the update to everyone who installed the plugin).
# If tests fail after the merge, the merge is aborted and nothing changes on main.
set -euo pipefail
export IRPF_SKIP_FLOW_TEST=1   # the propose/check/accept self-test must not recurse into itself
[[ $# -eq 1 ]] || { echo "usage: $0 <branch>" >&2; exit 2; }
BRANCH="$1"
TOOLS="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(git -C "$TOOLS" rev-parse --show-toplevel)"
cd "$ROOT"
[[ "$(git branch --show-current)" == "main" ]] || { echo "error: main checkout must be on branch main" >&2; exit 1; }
if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then echo "error: main has uncommitted tracked changes" >&2; exit 1; fi
git rev-parse --verify -q "refs/heads/$BRANCH" >/dev/null || { echo "error: no such branch $BRANCH" >&2; exit 1; }
WT="$(git worktree list --porcelain | awk -v b="refs/heads/$BRANCH" '/^worktree /{p=$2} $1=="branch" && $2==b {print p}')"
[[ -n "$WT" ]] || { echo "error: no worktree for $BRANCH" >&2; exit 1; }

echo "### 1/6 check_proposal"
if ! "$TOOLS/check_proposal.sh" "$BRANCH"; then
  echo "REFUSED: checks failed for $BRANCH (see $WT/PROPOSAL_CHECKS.md). Fix and re-run, or tools/reject_update.sh." >&2
  exit 1
fi

CHANGED="$(uv run python "$TOOLS/verify_rules.py" --root "$WT" --rules "$WT/data/rules" --only-changed-vs main --list-changed)"
SUBJECT="rules update: merge $BRANCH ($(printf '%s\n' "$CHANGED" | grep -c . || true) params)"
MSG="$SUBJECT"$'\n\n'"Changed params:"$'\n'"$( [[ -n "$CHANGED" ]] && printf '%s\n' "$CHANGED" | sed 's/^/- /' || echo '- (none)')"$'\n\n'"Checks: see PROPOSAL_CHECKS.md of the proposal (pytest, updater tests, verify_rules, personal-data scan)."

echo "### 2/6 merge --no-ff (not committed until tests pass)"
PRE="$(git rev-parse HEAD)"
if ! git merge --no-ff --no-commit "$BRANCH"; then
  git merge --abort 2>/dev/null || true
  echo "REFUSED: merge conflict; main untouched" >&2; exit 1
fi
echo "### 3/6 tests on merged main"
if ! { uv run pytest -q && uv run pytest updater/tests -q; }; then
  git merge --abort || git reset --hard "$PRE"
  echo "REFUSED: tests failed after merge; merge aborted, main untouched at $PRE" >&2; exit 1
fi
# keep the repo root clean: proposal notes go to docs/proposals/<date>/ (date = branch suffix), in the same commit
DATE="${BRANCH##*/}"; PDIR="docs/proposals/$DATE"
for f in PROPOSAL.md PROPOSAL_CHECKS.md; do
  if [[ -f "$f" ]]; then
    mkdir -p "$PDIR"; mv -f "$f" "$PDIR/$f"; git add -f "$PDIR/$f"; git rm -q --cached --ignore-unmatch "$f"
  elif [[ -f "$WT/$f" ]]; then   # e.g. PROPOSAL_CHECKS.md written in the worktree but never committed on the branch
    mkdir -p "$PDIR"; cp "$WT/$f" "$PDIR/$f"; git add -f "$PDIR/$f"
  fi
done
NEWVER="$("$TOOLS/bump_version.sh")"
git add .claude-plugin/plugin.json .claude-plugin/marketplace.json
git commit -q -m "$MSG"$'\n\n'"Plugin version bumped to $NEWVER (every installed copy sees this as an update)."
echo "### 4/6 build cowork plugin"
"$TOOLS/build_cowork_plugin.sh"
echo "### 5/6 cleanup"
git worktree remove --force "$WT"
git branch -d "$BRANCH" >/dev/null

echo
echo "ACCEPTED $BRANCH -> main $(git rev-parse --short HEAD)"
echo "Changed params:"; [[ -n "$CHANGED" ]] && printf '%s\n' "$CHANGED" | sed 's/^/  - /' || echo "  (none)"
echo "Worktree $WT removed; branch deleted. Plugin version now $NEWVER."
echo "### 6/6 publish"
if git remote get-url origin >/dev/null 2>&1; then
  echo "Pushing main to origin ($(git remote get-url origin))."
  echo "WARNING: this push PUBLISHES the update to everyone who installed the plugin from this marketplace."
  git push origin main
  echo "PUBLISHED: origin/main is at $(git rev-parse --short HEAD)."
else
  echo "No remote named 'origin': nothing published. After adding it, run: git push origin main"
fi
