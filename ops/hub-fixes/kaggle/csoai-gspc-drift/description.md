## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-gspc-drift`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-gspc-drift -p ./dataset --unzip
```

Start by inspecting `drift_rail.json`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `eval.yaml`
- `manifest.jsonl`
- `drift_rail.json`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

**Independent measurement of GSPC drift, superseded snapshot. Not a certification.**

- Verify any card free: https://councilof.ai/gspc-verify/ · Catalog: https://councilof.ai/catalog.json · Methodology: https://councilof.ai/methodology/
- Live board: https://councilof.ai/api/gspc (read counts live; none are typed here)

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/gspc-drift at revision `a72afb5fe427db55dacfb69468425ad8877e21d3`, made 2026-10-06. The Hugging Face copy is the original; if the two differ, it wins.

# GSPC drift rail — day-over-day consistency

A longitudinal consistency signal over signed boards. `drift_rail.json` states its own
method in the file: day-over-day best-score delta on MEASURED boards with `n>=30`, thin-n boards excluded,
**no model judges** anywhere in the computation — the predicates are deterministic. Per axis it records the
boards in the window, the window bounds, and the deltas between consecutive timestamps. Drift is a
consistency signal, not a certification.

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
