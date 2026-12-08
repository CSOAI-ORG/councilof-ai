# `actions/mcp-audit` — Declared-vs-Observed MCP Verifier

Zero-dependency GitHub Action and CLI (`tools/mcp-audit/csoai_mcp_audit.py`) that inspects Python MCP servers for **Declared-vs-Observed behavioral mismatches** and emits an offline-verifiable **RFC 8785 (JCS) SCITT Measurement Capsule** (`csoai.measurement-capsule/v1`).

> **Measurement, not certification:** Reports exact `checked`, `failed`, and `not_measured` counts (`mcp.live-endpoint-reachability` is explicitly recorded in `not_measured` during offline CI runs).

## What It Measures

1. **`mcp.tool-side-effect-honesty`:** Parses `@mcp.tool` / `@server.call_tool` ASTs (plus 2-hop helper calls) for HTTP writes (`POST`/`PUT`/`DELETE`/`PATCH`), filesystem writes, `subprocess`, and SQL mutations (`INSERT`/`UPDATE`/`DELETE`/`DROP`), flagging tools whose docstrings or `readOnlyHint: true` annotations claim read-only / local-only execution.
2. **`mcp.write-confirmation-gate`:** Checks whether AST-detected mutating tools invoke MCP host confirmation elicitation (`ctx.elicit`) or require an explicit `confirm*` parameter.
3. **`mcp.manifest-parity`:** Checks `pyproject.toml`, `server.json`, `.mcp.json`, and `.well-known/mcp/server-card.json` for version drift, non-existent declared tools, or plaintext `http://` / `localhost` `remotes[]`.

## Usage in Any GitHub Repository

```yaml
name: MCP Behavioral Audit
on: [push, pull_request]

jobs:
  mcp-audit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Measure MCP declared-vs-observed hygiene
        id: audit
        uses: CSOAI-ORG/councilof-ai/actions/mcp-audit@master
        with:
          target: "."
          output_capsule: "mcp-audit-capsule.json"
          fail_on_findings: "true"
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: mcp-measurement-capsule
          path: mcp-audit-capsule.json
```
