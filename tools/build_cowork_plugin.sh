#!/usr/bin/env bash
# Build dist/autonomo-tax.plugin for Claude Cowork (self-contained copy; rebuild after rules/KB changes).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/dist"; STAGE="$(mktemp -d)/autonomo-tax"
mkdir -p "$STAGE" "$OUT"
cp -R "$ROOT/.claude-plugin" "$ROOT/skills" "$ROOT/src" "$ROOT/data" "$ROOT/kb" "$STAGE/"
cp "$ROOT/pyproject.toml" "$ROOT/uv.lock" "$ROOT/profile.example.yaml" "$STAGE/"
cp "$ROOT/docs/CONTRACT.md" "$STAGE/CONTRACT.md"
rm -f "$STAGE/.claude-plugin/marketplace.json"
find "$STAGE" -name '__pycache__' -type d -prune -exec rm -rf {} +
cat > "$STAGE/.mcp.json" <<'JSON'
{
  "mcpServers": {
    "autonomo-tax": {
      "command": "/bin/sh",
      "args": ["-c", "PATH=\"/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$HOME/.cargo/bin:$PATH\"; exec uvx --from \"$AUTONOMO_TAX_ROOT\" autonomo-tax-mcp"],
      "env": {
        "AUTONOMO_TAX_ROOT": "${CLAUDE_PLUGIN_ROOT}",
        "AUTONOMO_TAX_RULES_DIR": "${CLAUDE_PLUGIN_ROOT}/data/rules",
        "AUTONOMO_TAX_KB_DIR": "${CLAUDE_PLUGIN_ROOT}/kb"
      }
    }
  }
}
JSON
# In the Cowork copy, the BOE monitor is not bundled: updates arrive by rebuilding this package.
python3 -I - "$STAGE/skills/autonomo-tax/SKILL.md" <<'PY'
import sys,re
p=sys.argv[1]; t=open(p).read()
t=re.sub(r"## Keeping data fresh.*", "## Keeping data fresh\n\nThis is the Cowork copy of the plugin: rules and KB are a snapshot from the build date shown by `get_rule` metadata. The BOE monitor runs in the user's Claude Code project (~/Spain/irpf); after rules change there, the package is rebuilt with tools/build_cowork_plugin.sh and reinstalled. If a question depends on a very recent law, say the snapshot may be stale.\n", t, flags=re.S)
open(p,"w").write(t)
PY
rm -f "$OUT/autonomo-tax.plugin"
(cd "$STAGE" && zip -qr "$OUT/autonomo-tax.plugin" . -x '*.DS_Store')
echo "$OUT/autonomo-tax.plugin"
