#!/usr/bin/env python3
"""Personal-data scan used by check_proposal.sh.

Fails (exit 1) on NIE-like [XYZ]\\d{7}[A-Z], IBAN-like ES\\d{22} (also grouped), 4-4-2-10 digit groups,
and on any line of the optional untracked file ~/.config/autonomo-tax/private-strings.txt
(one string per line, '#' comments allowed; matched case-insensitively, never printed in full).

Scope: by default only what a proposal ADDS relative to --base (diff base...HEAD + working tree + untracked);
--all scans every tracked/untracked non-ignored file.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

PATTERNS = {
    "NIE-like": re.compile(r"(?<![A-Za-z0-9])[XYZxyz]\d{7}[A-Za-z](?![A-Za-z0-9])"),
    "IBAN-like": re.compile(r"(?<![A-Za-z0-9])ES\d{2}(?: ?\d{4}){5}(?!\d)|(?<![A-Za-z0-9])ES\d{22}(?!\d)"),
    "CCC 4-4-2-10": re.compile(r"(?<!\d)\d{4}[ -]\d{4}[ -]\d{2}[ -]\d{10}(?!\d)"),
}
PRIVATE_FILE = Path.home() / ".config" / "autonomo-tax" / "private-strings.txt"
MAX_BYTES = 5_000_000


def git(root, *a):
    cp = subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True)
    return cp.stdout if cp.returncode == 0 else ""


def mask(s: str) -> str:
    return s[:2] + "*" * max(0, len(s) - 4) + s[-2:] if len(s) > 4 else "***"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--base", default="main")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    root = Path(a.root).resolve()

    private = []
    if PRIVATE_FILE.is_file():
        private = [l.strip() for l in PRIVATE_FILE.read_text(encoding="utf-8").splitlines()
                   if l.strip() and not l.lstrip().startswith("#")]
    print(f"[scan] private-strings.txt: {len(private)} string(s) loaded" if private
          else "[scan] private-strings.txt: not present (patterns only)")

    # (file, lineno, text) to scan
    items: list[tuple[str, int, str]] = []
    if a.all:
        files = git(root, "ls-files", "-co", "--exclude-standard").split("\n")
        for f in filter(None, files):
            p = root / f
            if p.is_file() and p.stat().st_size < MAX_BYTES:
                try:
                    for i, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                        items.append((f, i, l))
                except (UnicodeDecodeError, OSError):
                    pass
    else:
        cur, ln = None, 0
        diff = git(root, "diff", "--unified=0", "--no-color", a.base, "--")  # working tree + commits vs base
        for l in diff.splitlines():
            if l.startswith("+++ "):
                cur = l[6:] if l.startswith("+++ b/") else None
            elif l.startswith("@@"):
                m = re.search(r"\+(\d+)", l)
                ln = int(m.group(1)) if m else 0
            elif l.startswith("+") and cur:
                items.append((cur, ln, l[1:]))
                ln += 1
        for f in filter(None, git(root, "ls-files", "--others", "--exclude-standard").split("\n")):
            p = root / f
            if p.name == "PROPOSAL_CHECKS.md":
                continue
            if p.is_file() and p.stat().st_size < MAX_BYTES:
                try:
                    for i, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                        items.append((f, i, l))
                except (UnicodeDecodeError, OSError):
                    pass
        # private strings must never appear anywhere in the tree a proposal would merge into
        for f in filter(None, git(root, "ls-files").split("\n")):
            p = root / f
            if private and p.is_file() and p.stat().st_size < MAX_BYTES:
                try:
                    txt = p.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError):
                    continue
                low = txt.lower()
                for ps in private:
                    if ps.lower() in low:
                        items.append((f, 0, ps))  # re-detected below via private list

    hits = []
    for f, ln, text in items:
        for name, rx in PATTERNS.items():
            for m in rx.finditer(text):
                hits.append((f, ln, name, mask(m.group(0))))
        low = text.lower()
        for ps in private:
            if ps.lower() in low:
                hits.append((f, ln, "private-string", f"<{len(ps)} chars: {mask(ps)}>"))
    hits = sorted(set(hits))
    scope = "all files" if a.all else f"changes vs {a.base} + untracked (private strings: whole tree)"
    print(f"[scan] scope: {scope}; {len(items)} lines scanned")
    for f, ln, name, m in hits:
        print(f"  HIT {name}: {f}:{ln} {m}")
    print(f"[scan] {'FAIL' if hits else 'OK'}: {len(hits)} hit(s)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
