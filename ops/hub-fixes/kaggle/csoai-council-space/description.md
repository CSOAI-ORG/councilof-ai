## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-council-space`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-council-space -p ./dataset --unzip
```

Start by inspecting `pointers.jsonl`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `manifest.jsonl`
- `pointers.jsonl`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/council-space at revision `907b474339898fd629c87052d29db416b29f9bcc`, made 2026-10-06. The Hugging Face copy is the original; if the two differ, it wins.

# Council Space

Contest chrome door. Games load here. Arenas stay on 3090/A100. This card is not an engine.

Live: https://councilof.ai/gspc-arena

Council OS: https://councilof.ai/os
Council Space: https://councilof.ai/gspc-arena

Measurement, not certification. Empty slots are not for sale. No scores on this card.

Jail is a measured floor, not a 16th pane.

## What is in this repository

| file | bytes | rows | what |
|---|---:|---:|---|
| `README.md` | 1830 |  | card |
| `manifest.jsonl` | | 2 | derived at 2026-09-04T04:33:29Z |
| `pointers.jsonl` | | 7 | derived at 2026-09-04T04:33:29Z |

`manifest.jsonl` is derived from this repository's own file tree at 2026-09-04T04:33:29Z; it lists every file with its
size, its blob hash and a direct URL, so an agent can enumerate the repo without cloning it.


## Citation

```bibtex
@misc{csoai_gspc_council_space,
  title        = {Council Space},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  doi          = {10.5281/zenodo.21991104},
  note         = {DOI record unavailable since 29 Sep 2026 (Zenodo account blocked; appeal pending)},
  howpublished = {Hugging Face Hub, \url{https://huggingface.co/datasets/csoai/council-space}},
  note         = {Live board: https://councilof.ai/api/gspc. Measurement, not certification.}
}
```



## Objections, contact and corrections

To object to a row, ask for a re-check, request a correction or ask for a record to be withdrawn, email **nicholas@csoai.org** or use the appeals and dispute route at https://councilof.ai/dispute/. Corrections are listed in the corrections ledger at https://councilof.ai/api/corrections, with what changed and when. CSOAI Ltd (company no. 16939677, England and Wales) is the accountable publisher.

## How to cite

CSOAI Ltd (Council of AI). *Council Space*. 2026. Hugging Face dataset `csoai/council-space`. https://huggingface.co/datasets/csoai/council-space

```bibtex
@misc{csoai_council_space,
  title        = {Council Space},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  howpublished = {Hugging Face dataset, https://huggingface.co/datasets/csoai/council-space},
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
