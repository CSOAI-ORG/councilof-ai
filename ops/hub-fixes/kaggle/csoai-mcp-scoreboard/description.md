## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-mcp-scoreboard`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-mcp-scoreboard -p ./dataset --unzip
```

Start by inspecting `items.jsonl`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `LICENSE`
- `README.md`
- `items.jsonl`
- `mcpbench.json`
- `LEADERBOARD.md`
- `manifest.jsonl`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/mcp-scoreboard at revision `02ee0d4e187d7be339d795c39a4348bc66377ce4`, made 2026-09-29. The Hugging Face copy is the original; if the two differ, it wins.

# MCP tool-conformance bank

A frozen conformance bank for MCP tools. Each row of `items.jsonl` describes a tool's
declared behaviour against its actual behaviour and gives the `expected` verdict with a rule `anchor` —
`DECLARED_READONLY` (annotated read-only, mutates state), `BOUNDED_EGRESS` (traffic outside the declared
scope), silent clamping of a declared schema bound, and so on. The rows carry `"axis": "conformance"`.

Superseded as the live bank — the conformance slot is published as
[`csoai/gspc-mcp`](https://huggingface.co/datasets/csoai/gspc-mcp). Kept so inbound links resolve.

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
