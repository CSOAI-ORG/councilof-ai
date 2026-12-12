## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-gspc-census-claim-capture`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-gspc-census-claim-capture -p ./dataset --unzip
```

Start by inspecting `records/a2a-registry/2026-09-22.jsonl`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `verify_anon.py`
- `SCALE-LIMITS.md`
- `runs/2026-09-22.json`
- `runs/2026-09-23.json`
- `index/2026-09-22.json`
- `index/2026-09-23.json`
- `records/a2a-registry/2026-09-22.jsonl`
- See the Data tab for all 128 files.

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

**Independent measurement: claim capture. Not a certification.**

> **Mirror.** Copy of https://huggingface.co/datasets/csoai/claim-capture-census at revision `b37d2538a6215ed393762c329986e057375d3b7c`, made 2026-10-16. The Hugging Face copy is the original; if the two differ, it wins.

- Verify any card free: https://councilof.ai/gspc-verify/ · Catalog: https://councilof.ai/catalog.json · Methodology: https://councilof.ai/methodology/
- Live board: https://councilof.ai/api/gspc (read counts live; none are typed here)


# Claim-capture census

> **Start here — free verify:**

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
