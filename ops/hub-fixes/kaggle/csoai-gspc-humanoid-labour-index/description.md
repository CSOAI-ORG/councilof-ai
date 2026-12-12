## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-gspc-humanoid-labour-index`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-gspc-humanoid-labour-index -p ./dataset --unzip
```

Start by inspecting `axis-live.jsonl`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `eval.yaml`
- `skeleton.json`
- `manifest.jsonl`
- `axis-live.jsonl`
- `input-schema.json`
- `coverage-card.json`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/gspc-humanoid-labour-index at revision `fe622da7176bab9d5321860476150c693691d37e`, made 2026-10-07. The Hugging Face copy is the original; if the two differ, it wins.

# GSPC — humanoid labour index facts (Disclosure)



**In one line:** Does a named humanoid-robot vendor publish a dated deployment count on a stable URL? Yes/no facts from 8 frozen vendor URLs, behind the board's `humanoid-labour-index` axis. Empty cells stay empty. For robotics and labour analysts.

### Use it

```python
from datasets import load_dataset
ds = load_dataset("csoai/gspc-humanoid-labour-index", split="train")
print(ds[0])
```

- **Verify a signed card in your browser, free, no account:** [https://councilof.ai/gspc-verify/?ref=hf-gspc-humanoid-labour-index](https://councilof.ai/gspc-verify/?ref=hf-gspc-humanoid-labour-index)
- **For agents:** MCP endpoint `POST https://councilof.ai/mcp` (free read tools; call `tools/list`).
- **A row about you is wrong, or you want an endpoint left out?** Ask for a re-check or object: [https://councilof.ai/census/?ref=hf-gspc-humanoid-labour-index](https://councilof.ai/census/?ref=hf-gspc-humanoid-labour-index)

### Fresh data

This Hub copy is a dated snapshot. If it disagrees with the live source, the live source wins.

- `GET https://councilof.ai/api/gspc?axis=humanoid-labour-index` (free, live, this dataset's row of the board)
- Signed transparency root (Merkle, board key `did:web:csoai.org#board-attestation-1`): https://councilof.ai/root.json
- Daily signed index of every measurement capsule: [https://councilof.ai/measurement-capsules/](https://councilof.ai/measurement-capsules/?ref=hf-gspc-humanoid-labour-index) (also published on the Hub as [csoai/evidence-index](https://huggingface.co/datasets/csoai/evidence-index))
- **Pay per call for a fresh, signed capsule:** `GET https://councilof.ai/api/eunomia-data?feed=1` returns an x402 payment challenge for the signed derivative data feed of validated measurement series.
- Payment terms are published only in [https://councilof.ai/.well-known/x402.json](https://councilof.ai/.well-known/x402.json); this card quotes no price. Payment buys delivery and freshness, never a result, and verifying anything stays free.

### Cite

```bibtex
@misc{csoai_gspc_humanoid_labour_index,
  title        = {GSPC — humanoid labour index facts (Disclosure)},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  url          = {https://huggingface.co/datasets/csoai/gspc-humanoid-labour-index},
  note         = {Zenodo DOI 10.5281/zenodo.21991104: UNAVAILABLE since 29 Sep 2026 (Zenodo blocked the CSOAI account; appeal pending; status https://councilof.ai/interop/zenodo-status.json). Cite the served methodology: https://councilof.ai/signed/HOW-TO-VERIFY.md. Measurement, not certification.}
}
```

Measurement, not certification. This card adds no score or ranking of any company. A row marked UNMEASURED has not been measured; it is not a pass.




- SWIFT census (live): https://councilof.ai/api/swift
- XRPL reader (live): https://councilof.ai/api/xrpl

**MEASURED financial/domain axis** as **disclosure facts** on 8 frozen URLs (n=8). Not a model leaderboard. No accuracy, no fleet, no leader. Cells the live GET leaves empty stay empty — never invent hours/incidents.

Live status is the `humanoid-labour-index` row on `GET https://councilof.ai/api/gspc`. **Not a certificate.**

Council of AI · CSOAI Ltd (GB, Companies House 16939677).


**Live measurement.** This bank stands behind the `humanoid-labour-index` row of the live GSPC board: `GET https://councilof.ai/api/gspc?axis=humanoid-labour-index` (family, kind, status and n are on that row, never typed here; the whole board is `GET https://councilof.ai/api/gspc`). Measurement, not certification.


## What is in this repository

| file | bytes | rows | what |
|---|---:|---:|---|
| `README.md` | 2394 |  | card |
| `input-schema.json` | 1930 |  | JSON document |
| `coverage-card.json` | 1104 |  | JSON document |
| `eval.yaml` | 794 |  | config |
| `skeleton.json` | 747 |  | JSON document |
| `manifest.jsonl` | | 6 | derived at 2026-09-04T04:33:29Z |
| `axis-live.jsonl` | | 1 | derived at 2026-09-04T04:33:29Z |

`manifest.jsonl` is derived from this repository's own file tree at 2026-09-04T04:33:29Z; it lists every file with its
size, its blob hash and a direct URL, so an agent can enumerate the repo without cloning it.
`axis-live.jsonl` is a one-row snapshot of this axis as the live board returned it at that moment. It is a snapshot, not the authority.

## Citation

```bibtex
@misc{csoai_gspc_gspc_humanoid_labour_index,
  title        = {GSPC — humanoid labour index facts (Disclosure)},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  doi_status   = {Zenodo DOI 10.5281/zenodo.21991104: UNAVAILABLE since 29 Sep 2026 (Zenodo blocked the CSOAI account; appeal pending; status https://councilof.ai/interop/zenodo-status.json). Cite the served methodology: https://councilof.ai/signed/HOW-TO-VERIFY.md},
  howpublished = {Hugging Face Hub, \url{https://huggingface.co/datasets/csoai/gspc-humanoid-labour-index}},
  note         = {Live board: https://councilof.ai/api/gspc. Measurement, not certification.}
}
```


## Correction — coverage-card.json understates this axis

`coverage-card.json` in this repo states **`status: UNMEASURED`, `n: 0`** for
`humanoid-labour-index`. The live board disagrees, and the board is right:

| source | status | n | bench |
|---|---|---|---|
| `coverage-card.json` (signed, this repo) | UNMEASURED | 0 | — |
| [`GET /api/gspc`](https://councilof.ai/api/gspc) (authority) | **MEASURED** | **8** | Disclosure |

Evidence for the board's figure:
[https://councilof.ai/interop/financial-measure-run-humanoid-labour-index.json](https://councilof.ai/interop/financial-measure-run-humanoid-labour-index.json)

The coverage card appears to be a template written when this dataset was created
(2026-09-05T00:11Z), independent of the measurement run it describes
(dated earlier). It is **signed**, and this estate does not edit signed
bytes — a silent correction to a signed artefact is the fault this ledger-keeping exists to
prevent. So the card stays as issued and the correction is published here instead.

**Cite the live board, not the card, for this axis.** Verification is free at
[https://councilof.ai/gspc-verify](https://councilof.ai/gspc-verify). Measurement, not certification.

*Correction published 2026-09-05 by an automated audit comparing every coverage card in the
csoai GSPC datasets against the live board. 7 of 8 disagreed in the same direction.*


## Wrapper doors + financial-fact runs (free densify 2026-09-14)

```
Live board: GET https://councilof.ai/api/gspc — quote `totals.public_count` with `totals.separation_public_count`, read at viewing time.
Lid: read `totals.lid` from https://councilof.ai/api/gspc at viewing time. TIE is TIE; UNTESTED is untested. Public leader scores do not establish a separated leader.
Hub cards: GET https://councilof.ai/api/hub-cards → quote counts.cells/measured/unmeasured LIVE (no typed triple)
Wrappers ledger (FREE HTML): https://councilof.ai/wrappers/
Wrapper door (metered x402): https://councilof.ai/api/wrapper?id=WRAPPED_SYMBOL_CHAIN — LIVE challenge https://councilof.ai/api/wrapper?id=usdc.e:arbitrum (402)
Free preview: https://councilof.ai/api/wrapper?id=usdc.e:arbitrum&preview=1 (200 preview card)
Verify: https://councilof.ai/gspc-verify
8 financial axes = fact runs (not leader scores): provenance-controls, reserve-attestation, regulatory-framework, distribution-integrity, custody-disclosure, ai-economy-index, human-labour-index, humanoid-labour-index — live status only from GET /api/gspc.
Measurement, never certification. No invent MEASURED. Printer only.
```



## Objections, contact and corrections

To object to a row, ask for a re-check, request a correction or ask for a record to be withdrawn, email **nicholas@csoai.org** or use the appeals and dispute route at https://councilof.ai/dispute/. Corrections are listed in the corrections ledger at https://councilof.ai/api/corrections, with what changed and when. CSOAI Ltd (company no. 16939677, England and Wales) is the accountable publisher.

## How to cite

CSOAI Ltd (Council of AI). *GSPC — humanoid labour index facts (Disclosure)*. 2026. Hugging Face dataset `csoai/gspc-humanoid-labour-index`. https://huggingface.co/datasets/csoai/gspc-humanoid-labour-index

```bibtex
@misc{csoai_gspc_humanoid_labour_index,
  title        = {GSPC — humanoid labour index facts (Disclosure)},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  howpublished = {Hugging Face dataset, https://huggingface.co/datasets/csoai/gspc-humanoid-labour-index},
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
