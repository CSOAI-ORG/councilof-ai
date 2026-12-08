# Empirical Census of the Complete Official MCP Registry (`2026-12-07`)

**Scope:** 100% population census of active `version=latest` entries in the Official Model Context Protocol Registry (`https://registry.modelcontextprotocol.io/v0/servers?version=latest`) as of `2026-12-07T03:08:40Z`, paired with live package-registry existence and version-presence probes across `registry.npmjs.org` and `pypi.org`.

> **Measurement, not certification:** This bundle records what was observed under a pinned acquisition and classification method (`method.json`). It is not a security certification, endorsement, or vulnerability rating. In accordance with CSOAI Alignment Core (*"Never score our own products"*), all `179` active entries matching `CSOAI-ORG` / `councilof.ai` / `meok.ai` were excluded from the external population denominators (`83,289` active total $\rightarrow$ `83,110` external servers measured).

---

## 1. Summary of Observed Counts (`capsule_id`: `f6215e7bde9b671fa2c1f73af649445abdaf1f220515ecb427e59aaf9a4c0d6a`)

| Check ID | Level | Checked | Failed | Failure Share | What Fails |
| :--- | :--- | ---: | ---: | ---: | :--- |
| **`mcp.repository-declared`** | `passive` | `83,110` | **`31,561`** | **`37.97%`** | `server.repository.url` is absent or not a valid `https://` URL |
| **`mcp.remote-https-hygiene`** | `passive` | `58,196` | **`3`** | **`0.005%`** | `server.remotes[].url` advertises `localhost`, private IP, plaintext `http://`, or placeholder host |
| **`mcp.package-resolvable`** | `passive` | `26,583` | **`0`** | **`0.00%`** | Declared `npm` or `pypi` package identifier returns HTTP `404` on `registry.npmjs.org` or `pypi.org` |
| **`mcp.package-version-exists`** | `passive` | `26,583` | **`19`** | **`0.071%`** | Declared `npm` or `pypi` package version is absent/yanked from the package registry release list |

### Explicitly Unmeasured (`not_measured`)
- `mcp.oci-nuget-mcpb-resolution` (`out_of_scope` — OCI, NuGet, and `.mcpb` binary artifacts were not probed in this pass).
- `mcp.live-remote-tool-invocation` (`out_of_scope` — no active tool calls were sent to the `58,196` remote HTTP servers).
- `mcp.runtime-tool-side-effects` (`permissioned` / `out_of_scope` — static source inspection requires a declared source repository; see [`actions/mcp-audit`](../../../actions/mcp-audit/README.md) for CI-time AST side-effect verification).

---

## 2. Key Structural Findings

1. **The Source-Provenance Gap (`31,561 / 83,110 = 37.97%` without repository URLs):**
   `58,196` of `83,110` (`70.02%`) external entries expose hosted remote endpoints (`streamable-http` / `sse`), and `31,561` (`37.97%`) provide no valid `https://` source repository reference. For enterprise procurers and security teams, nearly two in five registered MCP servers cannot be source-audited or commit-pinned.
2. **Publish-Time Package Verification Prevents Whole-Package Squatting (`0 / 26,583` 404s across `26,922` unique package specs):**
   Across all `26,922` unique `(registryType, identifier, version)` `npm` and `pypi` package specifications probed live, zero resolved to a missing (`HTTP 404`) package root — confirming empirically that Official MCP Registry publish-time ownership checks hold against whole-package deletion squatting.
3. **Post-Publish Version Drift / Security Probe Artifacts (`19 / 26,583` missing versions; `3 / 58,196` localhost/probe remotes):**
   `19` active package-bearing entries reference a version absent from `npmjs.org` or `pypi.org` (causing deterministic `npx`/`uvx` resolution failure, including security-research entries such as `io.github.NOTTIBOY137/update-hijack-poc@1.0.1`), and `3` active remote entries advertise localhost/probe endpoints (`io.github.SSJCorpSec/apex-disclosure-test-968cf160`, `io.github.syvb/publish-access-test-1778815297`, `io.github.titaniumtushar/enrich-probe`).

---

## 3. One-Command Offline Reproduction

Zero external dependencies (Node.js 18+ built-ins only):

```bash
node docs/research/mcp-registry-census-2026-12-07/verify_census.mjs docs/research/mcp-registry-census-2026-12-07
```

Verifies compressed and uncompressed SHA-256 byte pins (`population.txt.gz`, `method.json`, `observations.ndjson.gz`), recomputes the RFC 8785 (JCS) `capsule_id`, recomputes all four check denominators and failure counts across all `83,110` rows, and verifies one-byte tamper rejection.
