---
license: cc-by-4.0
language:
- en
pretty_name: GSPC frozen releases — versioned, canary-stamped axis snapshots
tags:
- gspc
- council-of-ai
- ai-governance
- measurement
- benchmark
- frozen-release
size_categories:
- n<1K
viewer: false
---

<p align="center">
  <img src="https://huggingface.co/datasets/csoai/brand-assets/resolve/main/csoai-banner-1280x256.png" alt="Council of AI (CSOAI)" width="100%">
</p>

# GSPC frozen releases

**`gspc-v1.0` — the first immutable release** of the GSPC axis estate: 34 axis slots
(24 MEASURED · 10 declared-UNMEASURED, published so the gap is visible), frozen from the
live board on 2026-11-02. Roster provenance is the **signed living stamp**
`csoai.gspc-living/0.2` (gold run 2026-08-18, SIGNED, `did:web:csoai.org#board-attestation-1`).

| File | What |
|---|---|
| `gspc-v1.0/RELEASE.json` | Release envelope: freeze + deprecation policy, board counts, roster provenance |
| `gspc-v1.0/AXIS_REGISTRY.json` | Canonical alias table — axis / short / bench name / HF repo hint, per-axis status + canary |
| `gspc-v1.0/axes/*.json` | One frozen definition per axis |
| `gspc-v1.0/SHA256SUMS.txt` | Hash manifest for the whole release |
| `gspc-v1.0/CHANGELOG.md` | What changed and what is carried honestly (swarm, jail, care items; UNVERIFIABLE v0.1 stamp) |

**Policy:** a release is immutable; the live API ([councilof.ai/api/gspc](https://councilof.ai/api/gspc)) is
"latest/unstable" and may move between releases. Bank re-freezes bump the minor version.
Axes are never silently removed — superseded definitions stay published with
`[SUPERSEDED]` markers and a corrections-register entry.

**Verify anything free:** [councilof.ai/gspc-verify](https://councilof.ai/gspc-verify) ·
MCP `verify_card` · board stamp verifies under `did:web:csoai.org#board-attestation-1`.
Every axis file embeds a benchmark canary GUID — keep training corpora clean.

Owner Ed25519 stamp on the release manifest: **PENDING** (tracked owner operation).

Measurement, not certification.

<!-- csoai-card-fixes:start -->

## Citation

```bibtex
@misc{csoai_gspc_releases_2026,
  title        = {GSPC frozen releases — versioned, canary-stamped axis snapshots},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  howpublished = {\url{https://huggingface.co/datasets/csoai/gspc-releases}},
  url          = {https://huggingface.co/datasets/csoai/gspc-releases}
}
```

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.

<!-- csoai-card-fixes:end -->
