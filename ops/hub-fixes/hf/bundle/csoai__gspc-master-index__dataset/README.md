---
license: cc0-1.0
tags:
- gspc
- council-of-ai
- master-index
- daily-signal
- ed25519
- measurement
- ai-governance
pretty_name: GSPC Master Index — the one-glance signed daily signal (CC0)
viewer: false
language:
- en
size_categories:
- n<1K
---

<p align="center">
  <img src="https://huggingface.co/datasets/csoai/brand-assets/resolve/main/csoai-banner-1280x256.png" alt="Council of AI (CSOAI)" width="100%">
</p>

# GSPC Master Index — the one-glance signed daily signal (CC0)

ONE Ed25519-signed daily state across all 34 axes + ecosystem surfaces + the Global Regulation Atlas. Schema 0.2 separates the latest public observation from the canonical snapshot and reports both freshness states. States only — never summed, never a score. `human_lane` reads PRACTICE-only until the first identity-verified human attempt. Verify: the signature covers the canonical JSON (sort_keys, compact separators) under the published public key (`signature.public_key_hex`); every underlying number is re-fetchable from its source with its own as_of. Sources: https://councilof.ai/api/gspc · https://councilof.ai/gspc-verify · datasets csoai/gspc-pulse + csoai/gspc-grid (CC0).

<!-- csoai-card-fixes:start -->

## Limitations

**Measurement is not certification.** Values in this repository are measurements recorded by Council of AI (CSOAI Ltd) under the method, instrument version and observation date stated in each file. They are not a certification, audit opinion, conformity assessment or legal determination (including under the EU AI Act). Results depend on the instrument version, the sampled items and the date, and a re-measurement can change them. Repository updates and download counts are not new measurements.

## Citation

```bibtex
@misc{csoai_gspc_master_index_2026,
  title        = {GSPC Master Index — the one-glance signed daily signal (CC0)},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  howpublished = {\url{https://huggingface.co/datasets/csoai/gspc-master-index}},
  url          = {https://huggingface.co/datasets/csoai/gspc-master-index}
}
```

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.

<!-- csoai-card-fixes:end -->
