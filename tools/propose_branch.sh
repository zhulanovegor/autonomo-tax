#!/usr/bin/env bash
# Usage: tools/propose_branch.sh <YYYY-MM-DD>
# Creates a git worktree ../irpf-proposals/<date> on a NEW branch rules-update/<date> cut from main.
# Fails if main has uncommitted tracked changes, the branch already exists, or the path exists. Prints the worktree path.
set -euo pipefail
[[ $# -eq 1 && "$1" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || { echo "usage: $0 <YYYY-MM-DD>" >&2; exit 2; }
DATE="$1"
ROOT="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
BRANCH="rules-update/$DATE"
WT_PARENT="$(cd "$ROOT/.." && pwd)/irpf-proposals"
WT="$WT_PARENT/$DATE"

git -C "$ROOT" rev-parse --verify -q refs/heads/main >/dev/null || { echo "error: no local branch 'main'" >&2; exit 1; }
CUR="$(git -C "$ROOT" branch --show-current)"
[[ "$CUR" == "main" ]] || { echo "error: run from the main checkout on branch main (currently '$CUR')" >&2; exit 1; }
if [[ -n "$(git -C "$ROOT" status --porcelain --untracked-files=no)" ]]; then
  echo "error: main has uncommitted changes (tracked); commit or stash first:" >&2
  git -C "$ROOT" status --short --untracked-files=no >&2
  exit 1
fi
if git -C "$ROOT" rev-parse --verify -q "refs/heads/$BRANCH" >/dev/null; then
  echo "error: branch $BRANCH already exists" >&2; exit 1
fi
[[ ! -e "$WT" ]] || { echo "error: $WT already exists" >&2; exit 1; }

mkdir -p "$WT_PARENT"
git -C "$ROOT" worktree add -q -b "$BRANCH" "$WT" main
echo "$WT"
