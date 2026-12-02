#!/usr/bin/env bash
# Usage: tools/bump_version.sh [patch|minor|major]   (default: patch)
# Bumps the version in .claude-plugin/plugin.json and .claude-plugin/marketplace.json consistently.
# Refuses if the two files disagree. Prints the new version. Does not commit.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
python3 -I - "$ROOT/.claude-plugin/plugin.json" "$ROOT/.claude-plugin/marketplace.json" "${1:-patch}" <<'PY'
import json, re, sys
plugin_f, market_f, part = sys.argv[1:4]
if part not in ("patch", "minor", "major"):
    sys.exit(f"error: unknown part {part!r} (patch|minor|major)")
plugin = json.load(open(plugin_f, encoding="utf-8"))
market = json.load(open(market_f, encoding="utf-8"))
entries = [p for p in market.get("plugins", []) if p.get("name") == plugin["name"]]
if len(entries) != 1:
    sys.exit(f"error: marketplace.json must list exactly one plugin named {plugin['name']!r}")
cur = plugin.get("version", "")
if entries[0].get("version") != cur:
    sys.exit(f"error: version mismatch: plugin.json={cur!r} marketplace.json={entries[0].get('version')!r}; fix by hand first")
m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", cur)
if not m:
    sys.exit(f"error: version {cur!r} is not MAJOR.MINOR.PATCH")
a, b, c = map(int, m.groups())
new = {"patch": f"{a}.{b}.{c+1}", "minor": f"{a}.{b+1}.0", "major": f"{a+1}.0.0"}[part]
plugin["version"] = entries[0]["version"] = new
for f, d in ((plugin_f, plugin), (market_f, market)):
    with open(f, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
print(new)
PY
