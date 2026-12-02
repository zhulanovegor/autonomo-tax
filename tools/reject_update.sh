#!/usr/bin/env bash
# Usage: tools/reject_update.sh <branch>   (e.g. rules-update/2026-12-02)
# Removes the proposal worktree (if any) and force-deletes the branch. Nothing is merged.
set -euo pipefail
[[ $# -eq 1 ]] || { echo "usage: $0 <branch>" >&2; exit 2; }
BRANCH="$1"
ROOT="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
[[ "$BRANCH" == rules-update/* ]] || { echo "error: refusing to touch non rules-update/* branch '$BRANCH'" >&2; exit 1; }
git -C "$ROOT" rev-parse --verify -q "refs/heads/$BRANCH" >/dev/null || { echo "error: no such branch $BRANCH" >&2; exit 1; }
WT="$(git -C "$ROOT" worktree list --porcelain | awk -v b="refs/heads/$BRANCH" '/^worktree /{p=$2} $1=="branch" && $2==b {print p}')"
if [[ -n "$WT" ]]; then
  git -C "$ROOT" worktree remove --force "$WT"
  echo "removed worktree $WT"
fi
git -C "$ROOT" worktree prune
git -C "$ROOT" branch -D "$BRANCH" >/dev/null
echo "rejected: branch $BRANCH deleted, nothing merged"
