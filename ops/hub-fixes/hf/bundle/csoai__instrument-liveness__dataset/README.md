---
viewer: false
pretty_name: Instrument liveness reports
tags:
- council-of-ai
language:
- en
size_categories:
- n<1K
---


<p align="center">
  <img src="https://huggingface.co/datasets/csoai/brand-assets/resolve/main/csoai-banner-1280x256.png" alt="Council of AI (CSOAI)" width="100%">
</p>

# Instrument liveness reports

Daily liveness reports for the Council of AI measurement instruments, one folder per day, each with a JSON report and a Markdown summary. They record whether each instrument answered; they are not measurement results.

For published results, use the live board at https://councilof.ai/api/gspc and the methodology at https://councilof.ai/methodology/.

Measurement, not certification. Operated by CSOAI Ltd.

<!-- csoai-card-fixes:start -->

## Front door

Council of AI publishes its live measurement board and methods at [https://councilof.ai](https://councilof.ai).

## Limitations

**Measurement is not certification.** Values in this repository are measurements recorded by Council of AI (CSOAI Ltd) under the method, instrument version and observation date stated in each file. They are not a certification, audit opinion, conformity assessment or legal determination (including under the EU AI Act). Results depend on the instrument version, the sampled items and the date, and a re-measurement can change them. Repository updates and download counts are not new measurements.

## Citation

```bibtex
@misc{csoai_instrument_liveness_2026,
  title        = {instrument liveness},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  howpublished = {\url{https://huggingface.co/datasets/csoai/instrument-liveness}},
  url          = {https://huggingface.co/datasets/csoai/instrument-liveness}
}
```

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.

<!-- csoai-card-fixes:end -->
