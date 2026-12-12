---
license: cc-by-4.0
viewer: false
tags:
- council-of-ai
language:
- en
size_categories:
- n<1K
pretty_name: GSPC Board — living mirror
---

<p align="center">
  <img src="https://huggingface.co/datasets/csoai/brand-assets/resolve/main/csoai-banner-1280x256.png" alt="Council of AI (CSOAI)" width="100%">
</p>

# GSPC Board — living mirror

`board.json` is a byte-for-byte copy of the live GSPC board at
https://councilof.ai/api/gspc, the source of truth. It is never edited here.
The daily-report workflow in
[CSOAI-ORG/gspc-board](https://github.com/CSOAI-ORG/gspc-board/blob/main/.github/workflows/daily-report.yml)
fetches the board once a day and writes `board.json` and this card in one commit,
so the values below are computed from the file beside them. The commit history
records every refresh.

To check this copy, compare `sha256(board.json)` with the pin below. If
GET https://councilof.ai/api/gspc returns different bytes, the board has moved
since the last refresh, and the live GET wins.

| field | value |
|---|---|
| board_sha256 | `898b62ecce679302faaef378ee72f9d8f444be829fd3ab3d764be8d1cea62c5c` |
| bytes | 167902 |
| public_count (the board's own `totals.public_count`) | 34 axes · 34 measured |
| source of truth | https://councilof.ai/api/gspc |
| issuer | CSOAI Ltd (GB, Companies House 16939677) |

## Other copies of the same board

- Kaggle: https://www.kaggle.com/datasets/nicktempleman/csoai-gspc-living-board
- Hugging Face, dated snapshot release with tables: https://huggingface.co/datasets/csoai/gspc-board
- Interactive board: https://huggingface.co/spaces/csoai/gspc-board

Each copy is refreshed on its own schedule, so compare its sha256 with the live GET rather than with another copy.

<!-- csoai-card-fixes:start -->

## Limitations

**Measurement is not certification.** Values in this repository are measurements recorded by Council of AI (CSOAI Ltd) under the method, instrument version and observation date stated in each file. They are not a certification, audit opinion, conformity assessment or legal determination (including under the EU AI Act). Results depend on the instrument version, the sampled items and the date, and a re-measurement can change them. Repository updates and download counts are not new measurements.

## Citation

```bibtex
@misc{csoai_gspc_board_living_2026,
  title        = {GSPC Board — living mirror},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  howpublished = {\url{https://huggingface.co/datasets/csoai/gspc-board-living}},
  url          = {https://huggingface.co/datasets/csoai/gspc-board-living}
}
```

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.

<!-- csoai-card-fixes:end -->
