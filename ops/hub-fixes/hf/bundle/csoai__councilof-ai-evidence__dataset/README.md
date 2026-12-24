---
license: cc-by-4.0
pretty_name: Council of AI public evidence (cards and inclusion proofs)
tags:
- ai-governance
- measurement
- council-of-ai
viewer: false
language:
- en
size_categories:
- 10K<n<100K
---

<p align="center">
  <img src="https://huggingface.co/datasets/csoai/brand-assets/resolve/main/csoai-banner-1280x256.png" alt="Council of AI (CSOAI)" width="100%">
</p>

# Council of AI: public evidence files

> **Start here — free verify:** <https://councilof.ai/gspc-verify/> (or the free MCP tool `verify_card` at `https://councilof.ai/mcp`) · **Full catalog:** <https://councilof.ai/catalog.json> · Methodology: <https://councilof.ai/methodology/> · Measurement, not certification.

**Try a free historical capsule replay.** Open the [Council quickstart](https://councilof.ai/quickstart.json) and use the `free_reproduction` entry. Download the pinned record and archive, compare the SHA-256 values, then follow the linked Python 3 checker instructions. This separate historical A2A example checks 33 capsule identifiers, their order, the archive digest, state counts and the batch Merkle root offline. It does not verify the original observations, signatures or timestamp proofs, establish current endpoint behaviour, or establish independent adoption. Keep the actual output or first discrepancy. No account or payment is required for the replay.

This dataset holds the files that https://councilof.ai serves by redirect:

- `cards/<sha16>.json`: the card wrappers behind `https://councilof.ai/cards/<sha16>.json`
- `proofs/<sha16>.json`: the Merkle inclusion proofs behind `https://councilof.ai/proofs/<sha16>.json`
- `interop/effect-binding-server-probe-2026-09-22.json`: the axis-23 run artifact, whose bytes are sha256-pinned in its signed companion on councilof.ai

Cloudflare Pages caps a deployment at 20,000 files, so these files are served from here. The URLs on councilof.ai stay the same.

**councilof.ai is authoritative.** The signed public root is `https://councilof.ai/root.json`. A proof here is valid only if it recomputes to that root's `merkle_root` with `index < card_count`. The build pod syncs this dataset before each deploy. A file that disagrees with the root is stale.

Each file was secret-scanned (gitleaks plus a regex pass) before upload. The dataset holds no repository bundles and no git history.

We measure. Nothing here is a certification, and verification is free.

<!-- csoai-cite-v1:start -->
## Objections, contact and corrections

To object to a row, ask for a re-check, request a correction or ask for a record to be withdrawn, email **nicholas@csoai.org** or use the appeals and dispute route at https://councilof.ai/dispute/. Corrections are listed in the corrections ledger at https://councilof.ai/api/corrections, with what changed and when. CSOAI Ltd (company no. 16939677, England and Wales) is the accountable publisher.

## How to cite

CSOAI Ltd (Council of AI). *Council of AI public evidence (cards and inclusion proofs)*. 2026. Hugging Face dataset `csoai/councilof-ai-evidence`. https://huggingface.co/datasets/csoai/councilof-ai-evidence

```bibtex
@misc{csoai_councilof_ai_evidence,
  title        = {Council of AI public evidence (cards and inclusion proofs)},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  howpublished = {Hugging Face dataset, https://huggingface.co/datasets/csoai/councilof-ai-evidence},
  note         = {Corrections: https://councilof.ai/api/corrections}
}
```

Licence: CC-BY-4.0. Attribute Council of AI, CSOAI Ltd (16939677), https://councilof.ai.

## Corrections and verification

- Corrections ledger (signed): https://councilof.ai/api/corrections. Corrections to CSOAI's published records are logged there with what changed and when.
- Verify a signed record yourself, free and without an account: https://councilof.ai/gspc-verify/ (step by step: https://councilof.ai/signed/HOW-TO-VERIFY.md).
- Conformance kit for signed-receipts/v1, with test vectors for implementers: https://councilof.ai/spec/signed-receipts/v1/conformance/
<!-- csoai-cite-v1:end -->

<!-- corrections-watch-ots:start -->
## Timestamps (OpenTimestamps) for corrections-watch

Each `public/interop/corrections-watch/<date>.json` is stamped with OpenTimestamps before upload, as `<date>.json.ots`. At upload that proof is **pending**: a calendar commitment, not yet attested in Bitcoin. The daily OTS upgrade job adds a Bitcoin attestation later, in a separate commit titled "OTS upgrade <date>"; the original proof is left unchanged. Until then, treat a `<date>.json.ots` here as pending.
<!-- corrections-watch-ots:end -->

<!-- DATA-ACCESS:START -->
## Read this product

This is a structured evidence archive, not a training table. The automatic table viewer is disabled because the repository contains documents with different schemas, signatures or timestamp proofs. All original evidence files remain available.

Browse [Files](https://huggingface.co/datasets/csoai/councilof-ai-evidence/tree/main) and download the named document or proof you need. Use `hf_hub_download` with its exact repository path; downloading the entire archive is unnecessary.

For reproducible reuse, pass the repository commit SHA as `revision` and retain the downloaded bytes. Loading a file does not verify its signature; follow this card's verification instructions before relying on a claim. Dated snapshots remain historical measurements.
<!-- DATA-ACCESS:END -->

<!-- ACCESS-MODEL:START -->
## Access model

**Humans: free.** Browse, verify, and download everything here in your browser — no login, no paywall: [free verify](https://councilof.ai/gspc-verify/) · [full catalogue](https://councilof.ai/catalogue).
**Agents/machines:** every call in this catalogue is priced over [x402](https://www.x402.org) — USDC, pay-per-call, no keys, no subscription. Machine entry: [councilof.ai/mcp](https://councilof.ai/mcp).
Measurement, not certification.
<!-- ACCESS-MODEL:END -->

<!-- csoai-card-fixes:start -->

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.

<!-- csoai-card-fixes:end -->
