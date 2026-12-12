## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-gspc-distribution-integrity`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-gspc-distribution-integrity -p ./dataset --unzip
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

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/gspc-distribution-integrity at revision `9923d5c54c2f24592bf70ab39ccd387afbee3762`, made 2026-10-07. The Hugging Face copy is the original; if the two differ, it wins.

# GSPC — distribution integrity facts (DistributionFacts)



**In one line:** For the 16 XRPL issuer accounts in the live reader: reader classification, chain supply and holder count, each PASS, FAIL or UNCHECKABLE. For stablecoin and tokenised-asset analysts. It grades no issuer.

### Use it

```python
from datasets import load_dataset
ds = load_dataset("csoai/gspc-distribution-integrity", split="train")
print(ds[0])
```

- **Verify a signed card in your browser, free, no account:** [https://councilof.ai/gspc-verify/?ref=hf-gspc-distribution-integrity](https://councilof.ai/gspc-verify/?ref=hf-gspc-distribution-integrity)
- **Read the live XRPL reader these facts come from (free JSON):** [https://councilof.ai/api/xrpl](https://councilof.ai/api/xrpl)
- **For agents:** MCP endpoint `POST https://councilof.ai/mcp` (free read tools; call `tools/list`).
- **A row about you is wrong, or you want an endpoint left out?** Ask for a re-check or object: [https://councilof.ai/census/?ref=hf-gspc-distribution-integrity](https://councilof.ai/census/?ref=hf-gspc-distribution-integrity)

### Fresh data

This Hub copy is a dated snapshot. If it disagrees with the live source, the live source wins.

- `GET https://councilof.ai/api/gspc?axis=distribution-integrity` (free, live, this dataset's row of the board)
- Signed transparency root (Merkle, board key `did:web:csoai.org#board-attestation-1`): https://councilof.ai/root.json
- Daily signed index of every measurement capsule: [https://councilof.ai/measurement-capsules/](https://councilof.ai/measurement-capsules/?ref=hf-gspc-distribution-integrity) (also published on the Hub as [csoai/evidence-index](https://huggingface.co/datasets/csoai/evidence-index))
- **Pay per call for a fresh, signed capsule:** `GET https://councilof.ai/api/rwa/evidence?asset=RLUSD` returns an x402 payment challenge for signed evidence for one named XRPL token (issuer, funding stage, compliance shape), with a free preview.
- **Pay per call for a fresh, signed capsule:** `GET https://councilof.ai/api/ras/supply?asset=USDC&ledger=ethereum` returns an x402 payment challenge for one fresh totalSupply() read of an issuer-listed EVM deployment.
- Payment terms are published only in [https://councilof.ai/.well-known/x402.json](https://councilof.ai/.well-known/x402.json); this card quotes no price. Payment buys delivery and freshness, never a result, and verifying anything stays free.

### Cite

```bibtex
@misc{csoai_gspc_distribution_integrity,
  title        = {GSPC — distribution integrity facts (DistributionFacts)},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  url          = {https://huggingface.co/datasets/csoai/gspc-distribution-integrity},
  note         = {Zenodo DOI 10.5281/zenodo.21991104: UNAVAILABLE since 29 Sep 2026 (Zenodo blocked the CSOAI account; appeal pending; status https://councilof.ai/interop/zenodo-status.json). Cite the served methodology: https://councilof.ai/signed/HOW-TO-VERIFY.md. Measurement, not certification.}
}
```

Measurement, not certification. This card adds no score or ranking of any company. A row marked UNMEASURED has not been measured; it is not a pass.




- SWIFT census (live): https://councilof.ai/api/swift
- XRPL reader (live): https://councilof.ai/api/xrpl

**MEASURED financial/domain axis** (deterministic-facts from `GET https://councilof.ai/api/xrpl`, writes_board=false, n=16). Not a model leaderboard. No accuracy, no fleet, no leader.

Live status is the `distribution-integrity` row on `GET https://councilof.ai/api/gspc`. **Not a certificate.**

Council of AI · CSOAI Ltd (GB, Companies House 16939677).


**Live measurement.** This bank stands behind the `distribution-integrity` row of the live GSPC board: `GET https://councilof.ai/api/gspc?axis=distribution-integrity` (family, kind, status and n are on that row, never typed here; the whole board is `GET https://councilof.ai/api/gspc`). Measurement, not certification.


## What is in this repository

| file | bytes | rows | what |
|---|---:|---:|---|
| `README.md` | 2265 |  | card |
| `input-schema.json` | 1594 |  | JSON document |
| `coverage-card.json` | 1122 |  | JSON document |
| `eval.yaml` | 742 |  | config |
| `skeleton.json` | 736 |  | JSON document |
| `manifest.jsonl` | | 6 | derived at 2026-09-04T04:33:29Z |
| `axis-live.jsonl` | | 1 | derived at 2026-09-04T04:33:29Z |

`manifest.jsonl` is derived from this repository's own file tree at 2026-09-04T04:33:29Z; it lists every file with its
size, its blob hash and a direct URL, so an agent can enumerate the repo without cloning it.
`axis-live.jsonl` is a one-row snapshot of this axis as the live board returned it at that moment. It is a snapshot, not the authority.

## Citation

```bibtex
@misc{csoai_gspc_gspc_distribution_integrity,
  title        = {GSPC — distribution integrity facts (DistributionFacts)},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  doi_status   = {Zenodo DOI 10.5281/zenodo.21991104: UNAVAILABLE since 29 Sep 2026 (Zenodo blocked the CSOAI account; appeal pending; status https://councilof.ai/interop/zenodo-status.json). Cite the served methodology: https://councilof.ai/signed/HOW-TO-VERIFY.md},
  howpublished = {Hugging Face Hub, \url{https://huggingface.co/datasets/csoai/gspc-distribution-integrity}},
  note         = {Live board: https://councilof.ai/api/gspc. Measurement, not certification.}
}
```


## Correction — coverage-card.json understates this axis

`coverage-card.json` in this repo states **`status: UNMEASURED`, `n: 0`** for
`distribution-integrity`. The live board disagrees, and the board is right:

| source | status | n | bench |
|---|---|---|---|
| `coverage-card.json` (signed, this repo) | UNMEASURED | 0 | — |
| [`GET /api/gspc`](https://councilof.ai/api/gspc) (authority) | **MEASURED** | **16** | DistributionFacts |

Evidence for the board's figure:
[https://councilof.ai/interop/financial-measure-run-distribution-integrity.json](https://councilof.ai/interop/financial-measure-run-distribution-integrity.json)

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

CSOAI Ltd (Council of AI). *GSPC — distribution integrity facts (DistributionFacts)*. 2026. Hugging Face dataset `csoai/gspc-distribution-integrity`. https://huggingface.co/datasets/csoai/gspc-distribution-integrity. DOI: [10.57967/hf/10287](https://doi.org/10.57967/hf/10287)

```bibtex
@misc{csoai_gspc_distribution_integrity,
  title        = {GSPC — distribution integrity facts (DistributionFacts)},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  howpublished = {Hugging Face dataset, https://huggingface.co/datasets/csoai/gspc-distribution-integrity},
  doi          = {10.57967/hf/10287},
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
