---
license: cc0-1.0
task_categories:
- text-classification
tags:
- gspc
- council-of-ai
- gpai
- eu-ai-act
- regulation
- atlas
- regulator-doors
- deadlines
- mica
- dora
pretty_name: GSPC Atlas — Global Regulation mirror (CC0)
viewer: false
language:
- en
size_categories:
- n<1K
---

<p align="center">
  <img src="https://huggingface.co/datasets/csoai/brand-assets/resolve/main/csoai-banner-1280x256.png" alt="Council of AI (CSOAI)" width="100%">
</p>

# GSPC Atlas — Global Regulation mirror (CC0)

Mirror of the Global Regulation Atlas public artifacts: the EU AI Act provision × estate-tooling grounding matrix (GPAI focus Arts 53–55 + Code of Practice; schema `csoai.gpai-matrix/0.1`) and the regulator doors calendar (schema `csoai.regulator-doors/0.1` — 23 dated doors across NYDFS, BoE, EBA and more).

Truth boundaries (verbatim from the sources): the matrix is DERIVED_GROUNDING — measurement, not certification; a door is a dated public procedure, not a determination; coverage statuses (WIRED/PARTIAL/UNMEASURED) are the estate's honest states.
Primary sources: https://councilof.ai/interop/gpai-matrix.json · regulator calendar maintained in the councilof-ai working repo.

<!-- csoai-card-fixes:start -->

## Citation

```bibtex
@misc{csoai_gspc_atlas_2026,
  title        = {GSPC Atlas — Global Regulation mirror (CC0)},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  howpublished = {\url{https://huggingface.co/datasets/csoai/gspc-atlas}},
  url          = {https://huggingface.co/datasets/csoai/gspc-atlas}
}
```

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.

<!-- csoai-card-fixes:end -->
