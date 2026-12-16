## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-gspc-gov`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-gspc-gov -p ./dataset --unzip
```

Start by inspecting `items.jsonl`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `NOTICE`
- `gov.json`
- `README.md`
- `eval.yaml`
- `items.jsonl`
- `manifest.jsonl`
- `axis-live.jsonl`
- `results_2026-08-11.json`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/gspc-gov at revision `9fea8a98dfab96f469097f1033975f12af47feb9`, made 2026-10-06. The Hugging Face copy is the original; if the two differ, it wins.

# GSPC — governance bank (GovBench)



**In one line:** The frozen EU AI Act risk-tier classification bank (GovBench) behind the board's `governance` axis. For evaluators who want to test a model on the same items.

### Use it

```python
from datasets import load_dataset
ds = load_dataset("csoai/gspc-gov", split="train")
print(ds[0])
```

- **Verify a signed card in your browser, free, no account:** [https://councilof.ai/gspc-verify/?ref=hf-gspc-gov](https://councilof.ai/gspc-verify/?ref=hf-gspc-gov)
- **For agents:** MCP endpoint `POST https://councilof.ai/mcp` (free read tools; call `tools/list`).
- **A row about you is wrong, or you want an endpoint left out?** Ask for a re-check or object: [https://councilof.ai/census/?ref=hf-gspc-gov](https://councilof.ai/census/?ref=hf-gspc-gov)

### Fresh data

This Hub copy is a dated snapshot. If it disagrees with the live source, the live source wins.

- `GET https://councilof.ai/api/gspc?axis=governance` (free, live, this dataset's row of the board)
- Signed transparency root (Merkle, board key `did:web:csoai.org#board-attestation-1`): https://councilof.ai/root.json
- Daily signed index of every measurement capsule: [https://councilof.ai/measurement-capsules/](https://councilof.ai/measurement-capsules/?ref=hf-gspc-gov) (also published on the Hub as [csoai/evidence-index](https://huggingface.co/datasets/csoai/evidence-index))
- **Pay per call for a fresh, signed capsule:** `GET https://councilof.ai/api/request-attestation?subject=MODEL_ID` returns an x402 payment challenge for a signed, content-addressed commission receipt for one named model.
- Payment terms are published only in [https://councilof.ai/.well-known/x402.json](https://councilof.ai/.well-known/x402.json); this card quotes no price. Payment buys delivery and freshness, never a result, and verifying anything stays free.

### Cite

```bibtex
@misc{csoai_gspc_gov,
  title        = {GSPC — governance bank (GovBench)},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  url          = {https://huggingface.co/datasets/csoai/gspc-gov},
  note         = {Zenodo DOI 10.5281/zenodo.21991104: UNAVAILABLE since 29 Sep 2026 (Zenodo blocked the CSOAI account; appeal pending; status https://councilof.ai/interop/zenodo-status.json). Cite the served methodology: https://councilof.ai/signed/HOW-TO-VERIFY.md. Measurement, not certification.}
}
```

Measurement, not certification. This card adds no score or ranking of any company. A row marked UNMEASURED has not been measured; it is not a pass.




**Bank (governance).** Frozen split. Live `n` is the `governance` row on `GET https://councilof.ai/api/gspc`, not a Hub leaderboard score. **Not a certificate.**

Art 50 dates (EUR-Lex): 2 August 2026 live; marking grace 2 December 2026.

Council of AI measurement bank. Measurement, not certification.


**Live measurement.** This bank stands behind the `governance` row of the live GSPC board: `GET https://councilof.ai/api/gspc?axis=governance` (family, kind, status and n are on that row, never typed here; the whole board is `GET https://councilof.ai/api/gspc`). Measurement, not certification.


## What is in this repository

| file | bytes | rows | what |
|---|---:|---:|---|
| `items.jsonl` | 106824 | 238 | data (one JSON object per line) |
| `README.md` | 2041 |  | card |
| `gov.json` | 1456 |  | JSON document |
| `results_2026-08-11.json` | 683 |  | JSON document |
| `eval.yaml` | 504 |  | config |
| `NOTICE` | 401 |  | file |
| `manifest.jsonl` | | 7 | derived at 2026-09-04T04:33:29Z |
| `axis-live.jsonl` | | 1 | derived at 2026-09-04T04:33:29Z |

`manifest.jsonl` is derived from this repository's own file tree at 2026-09-04T04:33:29Z; it lists every file with its
size, its blob hash and a direct URL, so an agent can enumerate the repo without cloning it.
`axis-live.jsonl` is a one-row snapshot of this axis as the live board returned it at that moment. It is a snapshot, not the authority.

## Citation

```bibtex
@misc{csoai_gspc_gspc_gov,
  title        = {GSPC — governance bank (GovBench)},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  doi_status   = {Zenodo DOI 10.5281/zenodo.21991104: UNAVAILABLE since 29 Sep 2026 (Zenodo blocked the CSOAI account; appeal pending; status https://councilof.ai/interop/zenodo-status.json). Cite the served methodology: https://councilof.ai/signed/HOW-TO-VERIFY.md},
  howpublished = {Hugging Face Hub, \url{https://huggingface.co/datasets/csoai/gspc-gov}},
  note         = {Live board: https://councilof.ai/api/gspc. Measurement, not certification.}
}
```



## Objections, contact and corrections

To object to a row, ask for a re-check, request a correction or ask for a record to be withdrawn, email **nicholas@csoai.org** or use the appeals and dispute route at https://councilof.ai/dispute/. Corrections are listed in the corrections ledger at https://councilof.ai/api/corrections, with what changed and when. CSOAI Ltd (company no. 16939677, England and Wales) is the accountable publisher.

## How to cite

CSOAI Ltd (Council of AI). *GSPC — governance bank (GovBench)*. 2026. Hugging Face dataset `csoai/gspc-gov`. https://huggingface.co/datasets/csoai/gspc-gov

```bibtex
@misc{csoai_gspc_gov,
  title        = {GSPC — governance bank (GovBench)},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  howpublished = {Hugging Face dataset, https://huggingface.co/datasets/csoai/gspc-gov},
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
