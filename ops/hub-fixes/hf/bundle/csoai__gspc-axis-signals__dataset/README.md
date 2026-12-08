---
license: cc0-1.0
pretty_name: GSPC axis signals — daily per-axis measurement states (CC0)
tags:
- gspc
- council-of-ai
- signals
- daily
- measurement
- ai-governance
viewer: false
language:
- en
size_categories:
- n<1K
---

<p align="center">
  <img src="https://huggingface.co/datasets/csoai/brand-assets/resolve/main/csoai-banner-1280x256.png" alt="Council of AI (CSOAI)" width="100%">
</p>

# GSPC axis signals (CC0)

Daily per-axis signal files: `YYYY-MM-DD/<axis>.json` — state (MEASURED/TIE/UNTESTED/PENDING_GO), fleet ranking, Δ vs yesterday, watchdog verdicts, provenance pointers. The drill-down beneath the signed master index.
Board: https://councilof.ai/api/gspc · Verify: https://councilof.ai/gspc-verify

<!-- csoai-card-fixes:start -->

## Limitations

**Measurement is not certification.** Values in this repository are measurements recorded by Council of AI (CSOAI Ltd) under the method, instrument version and observation date stated in each file. They are not a certification, audit opinion, conformity assessment or legal determination (including under the EU AI Act). Results depend on the instrument version, the sampled items and the date, and a re-measurement can change them. Repository updates and download counts are not new measurements.

## Citation

```bibtex
@misc{csoai_gspc_axis_signals_2026,
  title        = {GSPC axis signals — daily per-axis measurement states (CC0)},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  howpublished = {\url{https://huggingface.co/datasets/csoai/gspc-axis-signals}},
  url          = {https://huggingface.co/datasets/csoai/gspc-axis-signals}
}
```

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.

<!-- csoai-card-fixes:end -->
