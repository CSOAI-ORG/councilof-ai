## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-gspc-gap-index`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-gspc-gap-index -p ./dataset --unzip
```

Start by inspecting `current.json`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `eval.yaml`
- `current.json`
- `manifest.jsonl`
- `weeks/2026-W35.json`
- `weeks/2026-W36.json`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/gspc-gap-index at revision `eb6cbfdfa9651a868336ca2a8a373dac99a48d1b`, made 2026-10-06. The Hugging Face copy is the original; if the two differ, it wins.

# GSPC gap index

Live board: GET https://councilof.ai/api/gspc — quote `totals.public_count` and `totals.lid` only. Not certification.

Weekly tape of material claims with **no stranger-recomputable row**.

`current.json` tracks the live board. When `unmeasured_axes` is empty, the board has no declared hollow axis slots — the tape still records other hollow claims (stamps, indexes) without inventing scores.

This is not a ranking, not a rating, not a certification.

Files:

- `current.json` — latest week (live)
- `weeks/YYYY-Www.json` — dated snapshots

**UNMEASURED catalog when the board has empties.** Empty stays empty. Not a certificate.

## What is in this repository

| file | bytes | rows | what |
|---|---:|---:|---|
| `weeks/2026-W35.json` | 3469 |  | JSON document |
| `current.json` | 1741 |  | JSON document |
| `weeks/2026-W36.json` | 1741 |  | JSON document |
| `README.md` | 1363 |  | card |
| `eval.yaml` | 510 |  | config |
| `manifest.jsonl` | | 6 | derived at 2026-09-04T04:33:29Z |

`manifest.jsonl` is derived from this repository's own file tree at 2026-09-04T04:33:29Z; it lists every file with its
size, its blob hash and a direct URL, so an agent can enumerate the repo without cloning it.


## Citation

```bibtex
@misc{csoai_gspc_gspc_gap_index,
  title        = {GSPC gap index},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  doi_status   = {Zenodo DOI 10.5281/zenodo.21991104: UNAVAILABLE since 29 Sep 2026 (Zenodo blocked the CSOAI account; appeal pending; status https://councilof.ai/interop/zenodo-status.json). Cite the served methodology: https://councilof.ai/signed/HOW-TO-VERIFY.md},
  howpublished = {Hugging Face Hub, \url{https://huggingface.co/datasets/csoai/gspc-gap-index}},
  note         = {Live board: https://councilof.ai/api/gspc. Measurement, not certification.}
}
```



## Objections, contact and corrections

To object to a row, ask for a re-check, request a correction or ask for a record to be withdrawn, email **nicholas@csoai.org** or use the appeals and dispute route at https://councilof.ai/dispute/. Corrections are listed in the corrections ledger at https://councilof.ai/api/corrections, with what changed and when. CSOAI Ltd (company no. 16939677, England and Wales) is the accountable publisher.

## How to cite

CSOAI Ltd (Council of AI). *GSPC gap index*. 2026. Hugging Face dataset `csoai/gspc-gap-index`. https://huggingface.co/datasets/csoai/gspc-gap-index

```bibtex
@misc{csoai_gspc_gap_index,
  title        = {GSPC gap index},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  howpublished = {Hugging Face dataset, https://huggingface.co/datasets/csoai/gspc-gap-index},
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
