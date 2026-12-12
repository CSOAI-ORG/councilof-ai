---
license: cc0-1.0
pretty_name: Compliance-evidence daily crosswalk — frameworks × provisions × coverage
  states (CC0)
tags:
- gspc
- council-of-ai
- compliance
- dora
- eu-ai-act
- crosswalk
- evidence
- daily
configs:
- config_name: daily-snapshots
  data_files:
  - split: train
    path: 20??-??-??.jsonl
  default: true
- config_name: cell-states
  data_files:
  - split: train
    path: 20??-??-??-cell-states.jsonl
language:
- en
size_categories:
- 1K<n<10K
---

<p align="center">
  <img src="https://huggingface.co/datasets/csoai/brand-assets/resolve/main/csoai-banner-1280x256.png" alt="Council of AI (CSOAI)" width="100%">
</p>

# Compliance-evidence daily crosswalk (CC0)

Dated daily records mapping regulation frameworks to provisions to the estate's measurement coverage. States only — never a determination, never certification.

Files: `YYYY-MM-DD-index.json` (manifest) · `YYYY-MM-DD.jsonl` (records) · `2026-11-08-cell-states.jsonl` (per-cell states).
Verify the underlying evidence free: https://councilof.ai/gspc-verify

<!-- csoai-card-fixes:start -->

## Limitations

**Measurement is not certification.** Values in this repository are measurements recorded by Council of AI (CSOAI Ltd) under the method, instrument version and observation date stated in each file. They are not a certification, audit opinion, conformity assessment or legal determination (including under the EU AI Act). Results depend on the instrument version, the sampled items and the date, and a re-measurement can change them. Repository updates and download counts are not new measurements.

## Citation

```bibtex
@misc{csoai_compliance_evidence_2026,
  title        = {Compliance-evidence daily crosswalk — frameworks × provisions × coverage states (CC0)},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  howpublished = {\url{https://huggingface.co/datasets/csoai/compliance-evidence}},
  url          = {https://huggingface.co/datasets/csoai/compliance-evidence}
}
```

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.

<!-- csoai-card-fixes:end -->
