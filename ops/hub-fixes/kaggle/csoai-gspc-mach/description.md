## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-gspc-mach`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-gspc-mach -p ./dataset --unzip
```

Start by inspecting `items.jsonl`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `eval.yaml`
- `mach.json`
- `meta.json`
- `items.jsonl`
- `manifest.jsonl`
- `axis-live.jsonl`
- `machbench-draft.json`
- See the Data tab for all 9 files.

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

**Independent measurement of machinery conformity. Not a certification.**

- Verify any card free: https://councilof.ai/gspc-verify/ · Catalog: https://councilof.ai/catalog.json · Methodology: https://councilof.ai/methodology/
- Live board: https://councilof.ai/api/gspc (read counts live; none are typed here)

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/gspc-mach at revision `a871b74c614c2fa9473c22158c15e3a9425ac771`, made 2026-10-06. The Hugging Face copy is the original; if the two differ, it wins.

# GSPC — machinery conformity bank (MachBench)

Council of AI measurement bank. Measurement, not certification.

**Bank.** Frozen split. Live `n` is the matching axis on `GET https://councilof.ai/api/gspc`, not a Hub score. **Not a certificate.** Art 50 (EUR-Lex): 2 August 2026 live; marking grace 2 December 2026.


**Live measurement.** This bank stands behind the `machinery-conformity` row of the live GSPC board: `GET https://councilof.ai/api/gspc?axis=machinery-conformity` (family, kind, status and n are on that row, never typed here; the whole board is `GET https://councilof.ai/api/gspc`). Measurement, not certification.

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
