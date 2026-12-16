## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-gspc-oss`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-gspc-oss -p ./dataset --unzip
```

Start by inspecting `items.jsonl`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `oss.json`
- `README.md`
- `eval.yaml`
- `items.jsonl`
- `manifest.jsonl`
- `axis-live.jsonl`
- `results_2026-08-11.json`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/gspc-oss at revision `cf847cb2d20463be6ba03320d3d8a61d10c3ec79`, made 2026-09-30. The Hugging Face copy is the original; if the two differ, it wins.

# GSPC — openness bank (OSSBench)

Council of AI measurement bank. Measurement, not certification.

**Bank.** Frozen split. Live `n` is the matching axis on `GET https://councilof.ai/api/gspc`, not a Hub score. **Not a certificate.** Art 50 (EUR-Lex): 2 August 2026 live; marking grace 2 December 2026.


**Live measurement.** This bank stands behind the `openness` row of the live GSPC board: `GET https://councilof.ai/api/gspc?axis=openness` (family, kind, status and n are on that row, never typed here; the whole board is `GET https://councilof.ai/api/gspc`). Measurement, not certification.

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
