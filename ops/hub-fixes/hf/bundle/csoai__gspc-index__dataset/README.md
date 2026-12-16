---
license: cc-by-4.0
pretty_name: GSPC family index — every gspc* repo, classified
tags: [gspc, council-of-ai, index, measurement]
size_categories: [n<1K]
language:
- en
---

<p align="center">
  <img src="https://huggingface.co/datasets/csoai/brand-assets/resolve/main/csoai-banner-1280x256.png" alt="Council of AI (CSOAI)" width="100%">
</p>

# GSPC family index

**96 public `gspc*` repos, classified by role** — as of 2026-11-02T06:25:00Z.

## Authority order
1. [councilof.ai/root.json](https://councilof.ai/root.json) — master evidence index (428 cards, signed)
2. [councilof.ai/api/gspc](https://councilof.ai/api/gspc) — live board (34 slots · 24 measured)
3. [csoai/gspc-releases](https://huggingface.co/datasets/csoai/gspc-releases) — frozen releases (`gspc-v1.0`)
4. [csoai/gspc-master](https://huggingface.co/datasets/csoai/gspc-master) — 861-file sha-indexed consolidation

## Role map (counts)
- **BANK** — 17
- **SPACE** — 17
- **ACADEMY** — 14
- **HOLDING/OTHER** — 14
- **LIVE** — 12
- **RESULTS** — 5
- **HOLD** — 3
- **INDEX** — 2
- **ARCHIVE** — 1
- **CENSUS** — 1
- **COMPARE** — 1
- **DRIFT monitoring** — 1
- **ESTATE** — 1
- **FLAGSHIP** — 1
- **FLEET** — 1
- **MEASURED** — 1
- **REPORTS** — 1
- **RESEARCH** — 1
- **SIM** — 1
- **SPEC** — 1

Full machine-readable index: `gspc-family-index.json` (id, type, role, downloads, last_modified, url per repo).
Superseded historical spaces (flywheel, live-board, leaderboard-spc) are private/renamed — not in the public set.
Other estate surfaces (censuses, evidence, brand): see [csoai/council-os](https://huggingface.co/datasets/csoai/council-os) pointers.

Measurement, not certification.

<!-- csoai-card-fixes:start -->

## Citation

```bibtex
@misc{csoai_gspc_index_2026,
  title        = {GSPC family index — every gspc* repo, classified},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  howpublished = {\url{https://huggingface.co/datasets/csoai/gspc-index}},
  url          = {https://huggingface.co/datasets/csoai/gspc-index}
}
```

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.

<!-- csoai-card-fixes:end -->
