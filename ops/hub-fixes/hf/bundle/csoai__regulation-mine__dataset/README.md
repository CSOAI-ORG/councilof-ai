---
license: cc-by-4.0
pretty_name: The Regulation-Measurement Mine
configs:
- config_name: watch-findings-latest
  data_files:
  - split: train
    path: watch-findings-latest.jsonl
  default: true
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

# The Regulation-Measurement Mine - Council of AI

The daily index joining published regulation crosswalks (9 regimes, 63 article
rows), the live measurement board (34 axes), and the deadline register (22
deadlines with days-until) into one sha256-bound artifact.

Measurement, not certification. Every input is fetched live and its sha256
recorded at read time. OpenTimestamps proofs anchor the bytes to Bitcoin
(pending until confirmed; the proof's own state says which on every read).

- regulation-measurement-index-latest.json - the daily index
- *.ots - OpenTimestamps proofs for each artifact
- Producer: gspc-board Daily Report workflow (06:00 UTC) - source: councilof.ai

<!-- csoai-card-fixes:start -->

## Citation

```bibtex
@misc{csoai_regulation_mine_2026,
  title        = {The Regulation-Measurement Mine},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  howpublished = {\url{https://huggingface.co/datasets/csoai/regulation-mine}},
  url          = {https://huggingface.co/datasets/csoai/regulation-mine}
}
```

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.

<!-- csoai-card-fixes:end -->
