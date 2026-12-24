## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-measured-vs-reported`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-measured-vs-reported -p ./dataset --unzip
```

Start by inspecting `overlap.json`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `overlap.json`
- `manifest.jsonl`
- `measured_elo.json`
- `reported_rails.json`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/measured-vs-reported at revision `2e0a124845425bfb60ba0b6464c00342cdab6e92`, made 2026-09-29. The Hugging Face copy is the original; if the two differ, it wins.

# Measured vs reported — the empty table, on purpose

An honesty artefact, and deliberately close to empty. `overlap.json` would map
our measured Elo against third-party reported numbers, but its `state` reads *"UNKNOWN — no verified
cross-platform Elo for our fleet models yet (honest, not fabricated)"*, `cells` is `[]`, and the `gate` is
stated in the file: a reported cell is populated only when we hold a cited, attributed number for the **same
model** we measured. Until that holds, the table stays empty rather than plausible.

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
