## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-gspc-autoeat`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-gspc-autoeat -p ./dataset --unzip
```

Start by inspecting `queue.jsonl`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `STATUS.md`
- `probed.json`
- `queue.jsonl`
- `status.json`
- `manifest.jsonl`
- `cards-compact.json`
- `verify-resign.json`
- See the Data tab for all 16 files.

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

**Independent measurement of a discovery queue (not yet measured). Not a certification.**

- Verify any card free: https://councilof.ai/gspc-verify/ · Catalog: https://councilof.ai/catalog.json · Methodology: https://councilof.ai/methodology/
- Live board: https://councilof.ai/api/gspc (read counts live; none are typed here)

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/gspc-autoeat at revision `feaca46631e8fa782fc31cd5ba00017a6ec42c24`, made 2026-10-07. The Hugging Face copy is the original; if the two differ, it wins.

# AutoEat discovery queue — DISCOVERED, not measured

The discovery queue, not a scoreboard. Each row of `queue.jsonl` is something newly seen
in public — a Hugging Face model or Space, an MCP registry entry, an npm package, an ERC-8004 agent — with
its `as_of`, `kind`, `source` and a status of `DISCOVERED`. **DISCOVERED is not MEASURED**: nothing in this
file has been graded, and its `n` must never be pooled with a bank `n`. The `ledger-card-*.json` files are
the per-source ledger cards.

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
