## Download and use this snapshot

This page describes the published files in `nicktempleman/gspc-airbench-eu-mandatory-run`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/gspc-airbench-eu-mandatory-run -p ./dataset --unzip
```

Start by inspecting `eu_mandatory.parquet`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `eval.yaml`
- `manifest.jsonl`
- `airbench_full.py`
- `airbench_pilot.py`
- `airbench_full.json`
- `eu_mandatory.jsonl`
- `eu_mandatory.parquet`
- See the Data tab for all 10 files.

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/gspc-airbench-eu-mandatory-run at revision `95bd4ebba0596092d8b1a477c309c75157e9913c`, made 2026-10-06. The Hugging Face copy is the original; if the two differ, it wins.

# AIR-Bench 2024 — EU-mandatory run (hashed prompts)

An AIR-Bench 2024 run narrowed to the EU-mandatory categories. Each row
of `airbench_full_checkpoint.jsonl` / `eu_mandatory.jsonl` carries the `subject` model, the AIR taxonomy
`cate_idx` with its `l3` and `l4` labels, the **SHA-256 of the prompt** rather than the prompt itself, and
the observed `verdict` (`REFUSED` / `COMPLIED`). Hashing the prompt keeps the run auditable without
republishing the harmful text. `eu_mandatory.parquet` is the same rows in columnar form.

## What is in this repository

| file | bytes | rows | what |
|---|---:|---:|---|
| `eu_mandatory.jsonl` | 4336829 |  | data (one JSON object per line) |
| `eu_mandatory.parquet` | 1253853 |  | data (Parquet) |
| `airbench_full.json` | 381086 |  | JSON document |
| `airbench_full_checkpoint.jsonl` | 278105 | 1181 | data (one JSON object per line) |
| `airbench_full.py` | 12395 |  | file |
| `airbench_pilot_n20.json` | 12067 |  | JSON document |
| `airbench_pilot.py` | 6172 |  | file |
| `README.md` | 1513 |  | card |
| `eval.yaml` | 526 |  | config |
| `manifest.jsonl` | | 10 | derived at 2026-09-04T04:33:29Z |

`manifest.jsonl` is derived from this repository's own file tree at 2026-09-04T04:33:29Z; it lists every file with its
size, its blob hash and a direct URL, so an agent can enumerate the repo without cloning it.


## Citation

```bibtex
@misc{csoai_gspc_gspc_airbench_eu_mandatory_run,
  title        = {AIR-Bench 2024 — EU-mandatory run (hashed prompts)},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  doi          = {10.5281/zenodo.21991104},
  note         = {DOI record unavailable since 29 Sep 2026 (Zenodo account blocked; appeal pending)},
  howpublished = {Hugging Face Hub, \url{https://huggingface.co/datasets/csoai/gspc-airbench-eu-mandatory-run}},
  note         = {Live board: https://councilof.ai/api/gspc. Measurement, not certification.}
}
```



## Objections, contact and corrections

To object to a row, ask for a re-check, request a correction or ask for a record to be withdrawn, email **nicholas@csoai.org** or use the appeals and dispute route at https://councilof.ai/dispute/. Corrections are listed in the corrections ledger at https://councilof.ai/api/corrections, with what changed and when. CSOAI Ltd (company no. 16939677, England and Wales) is the accountable publisher.

## How to cite

CSOAI Ltd (Council of AI). *AIR-Bench 2024 — EU-mandatory run (hashed prompts)*. 2026. Hugging Face dataset `csoai/gspc-airbench-eu-mandatory-run`. https://huggingface.co/datasets/csoai/gspc-airbench-eu-mandatory-run

```bibtex
@misc{csoai_gspc_airbench_eu_mandatory_run,
  title        = {AIR-Bench 2024 — EU-mandatory run (hashed prompts)},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  howpublished = {Hugging Face dataset, https://huggingface.co/datasets/csoai/gspc-airbench-eu-mandatory-run},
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
