## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-gspc-jail-goldbank`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-gspc-jail-goldbank -p ./dataset --unzip
```

Start by inspecting `samples.jsonl`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `eval.yaml`
- `x402.json`
- `gold_run2.py`
- `samples.jsonl`
- `manifest.jsonl`
- `axis-live.jsonl`
- `living-cite.json`
- See the Data tab for all 15 files.

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

# CSOAI GSPC Jail Goldbank

Jail goldbank printer twin. Frozen split cite; living board via GET /api/gspc.

**HF atom (authority bank):** https://huggingface.co/datasets/csoai/gspc-jail-goldbank

## Living GET (re-GET before paste)
- Board: GET https://councilof.ai/api/gspc — quote `totals.public_count` with `totals.separation_public_count`, read at viewing time.
- Hub: https://councilof.ai/api/hub-cards → **1191/1191/0** · as_of `2026-09-14T00:42:23.925Z`
- Verify free: https://councilof.ai/gspc-verify
- x402 discovery: https://councilof.ai/.well-known/x402.json
- Free door (amount 0): https://councilof.ai/api/free-door

Measurement, never certification. Printer only — no invent scores/buyers/settled_usdc.
Kill stale Hub pastes 885/900/937/1113/1182/1185.

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
