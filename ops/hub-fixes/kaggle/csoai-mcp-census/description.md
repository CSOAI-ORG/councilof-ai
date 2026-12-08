## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-mcp-census`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-mcp-census -p ./dataset --unzip
```

Start by inspecting `mcp_census.jsonl`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `manifest.jsonl`
- `mcp_census.json`
- `mcp_census.jsonl`
- `mcp_live_atoms.json`
- `CURRENT-2026-09-25.json`
- `ledger-card-mcp-server-unsigned.json`
- `history/pre-current-readback-2026-09-25/README.md`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/mcp-census at revision `945be56cf9e29e6714ea41313f7e38f0503a8f0e`, made 2026-09-29. The Hugging Face copy is the original; if the two differ, it wins.

# MCP server census

DISCOVERED — read-only census of the public MCP (Model Context Protocol) server ecosystem. Keyless registry listing + MCP handshake `initialize` + `tools/list` **only** — never `tools/call`. Nothing published to any stranger server. The live board is `GET https://councilof.ai/api/gspc`. [![GSPC](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fcouncilof.ai%2Fapi%2Fgspc&query=%24.totals.public_count&label=GSPC&color=0B1F33)](https://councilof.ai/gspc-scoreboard)

**Historical own-server probe (1 September 2026).** The first server probed was our own
`councilof.ai/mcp` surface. The frozen sample records **7 tools at that time** (`board_totals get_axis verify_card
list_cards get_root get_card verify_inclusion`), all with valid `inputSchema` in that one probe. See the dated current readback below for its present tool list.


## Current public readback — 2026-09-25T04:15:15Z

The [dated machine-readable readback](CURRENT-2026-09-25.json) records a fresh `POST https://councilof.ai/mcp` `tools/list`: **13 named tools**. The separate live `GET https://councilof.ai/api/gspc` returned **23 declared axes, 23 measured**. Both exact response digests and the tool names are in that JSON; re-fetch the endpoints for later state.

The original `mcp_census.json`, `mcp_census.jsonl` and registry figures below are a **1 September 2026, 41-server historical sample**. Its own-server row correctly records seven tools *then*. Lower 22-axis and 12-tool statements were dated prior reads and are superseded for current use. This update did not re-probe the other 40 servers, call tools, measure correctness, sign or anchor a result, or establish adoption.

## Registries censused

- **modelcontextprotocol.io** (official, keyless): **2,000** server records fetched
  (cursor-paginated, bounded); **455** carry a resolvable remote URL.
- **Smithery** (keyless): **11,191** servers reported; 300 sampled.
- **Glama**: endpoint requires an API key → DISCOVERED, **not probed**.
- **PulseMCP**: v0beta is sunsetting (random-fail), v0.1 path not resolvable keyless → noted.

## Probe result (`mcp_census.json`)

- **41 servers probed** (ours first + a 40-server sample from the official registry's
  resolvable remote URLs). Handshake `initialize` + `tools/list` only.
- **21 LIVE / 20 DEAD → live-fraction 0.512.** 20 of the LIVE servers returned a
  schema-valid tool list. Roughly half of registry-listed remote MCP servers actually
  answer an MCP handshake.

## Files

- `mcp_census.jsonl` — flat viewer table, one row per probed server (41): `server_id`,
  `server_name`, `source_registry`, `url`, `probe_state` (LIVE/DEAD), `tool_count`,
  `schema_valid`, `as_of`. Nested tool-name lists live in `mcp_census.json`, not this table.
- `mcp_census.json` — registries, per-server three-state (reachable / tool-count / schema-valid).
- `mcp_live_atoms.json` — the LIVE servers with a readable, schema-valid tool list.
- `ledger-card-mcp-server-unsigned.json` — the `mcp.server` card-v0 atom
  (`sig_ed25519=null` — NO_LAPTOP_SIGN, queued for GHA OIDC signing).

## What this is not

- No `tools/call` was ever issued. Tool **correctness** is `unmeasured[]`.
- Auth-gated servers were not bypassed. Uptime is a single-point read, not monitored.
- Not a GSPC axis. No GSPC measure fields on any card.

**Measurement, not certification.** Verify a card (free, no account): https://councilof.ai/gspc-verify

## What is in this repository

| file | bytes | rows | what |
|---|---:|---:|---|
| `mcp_census.json` | 16421 |  | JSON document |
| `mcp_census.jsonl` | 10249 | 41 | data (one JSON object per line) |
| `mcp_live_atoms.json` | 6146 |  | JSON document |
| `README.md` | 3765 |  | card |
| `ledger-card-mcp-server-unsigned.json` | 2240 |  | JSON document |
| `manifest.jsonl` | | 6 | derived at 2026-09-04T04:33:29Z |

`manifest.jsonl` is derived from this repository's own file tree at 2026-09-04T04:33:29Z; it lists every file with its
size, its blob hash and a direct URL, so an agent can enumerate the repo without cloning it.


## Citation

```bibtex
@misc{csoai_gspc_mcp_census,
  title        = {MCP server census},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  doi          = {10.5281/zenodo.21991104},
  howpublished = {Hugging Face Hub, \url{https://huggingface.co/datasets/csoai/mcp-census}},
  note         = {Live board: https://councilof.ai/api/gspc. Measurement, not certification.}
}
```



## Objections, contact and corrections

To object to a row, ask for a re-check, request a correction or ask for a record to be withdrawn, email **nicholas@csoai.org** or use the appeals and dispute route at https://councilof.ai/dispute/. Corrections are listed in the corrections ledger at https://councilof.ai/api/corrections, with what changed and when. CSOAI Ltd (company no. 16939677, England and Wales) is the accountable publisher.

## How to cite

CSOAI Ltd (Council of AI). *MCP server census*. 2026. Hugging Face dataset `csoai/mcp-census`. https://huggingface.co/datasets/csoai/mcp-census

```bibtex
@misc{csoai_mcp_census,
  title        = {MCP server census},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  howpublished = {Hugging Face dataset, https://huggingface.co/datasets/csoai/mcp-census},
  note         = {Corrections: https://councilof.ai/api/corrections}
}
```

Licence: CC-BY-4.0. Attribute Council of AI, CSOAI Ltd (16939677), https://councilof.ai.

## Corrections and verification

- Corrections ledger (signed): https://councilof.ai/api/corrections. Corrections to CSOAI's published records are logged there with what changed and when.
- Verify a signed record yourself, free and without an account: https://councilof.ai/gspc-verify/ (step by step: https://councilof.ai/signed/HOW-TO-VERIFY.md).
- Conformance kit for signed-receipts/v1, with test vectors for implementers: https://councilof.ai/spec/signed-receipts/v1/conformance/

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
