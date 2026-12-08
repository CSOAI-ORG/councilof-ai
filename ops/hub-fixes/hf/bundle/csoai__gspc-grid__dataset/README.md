---
license: cc0-1.0
task_categories: [tabular-classification]
tags: [gspc, council-of-ai, measurement-grid, ai-governance, coverage, regulation, mcp, x402, kev, regulator-doors, gpai, eu-ai-act, transparency]
pretty_name: GSPC Measurement Grid — the coverage lattice (CC0)
language:
- en
size_categories:
- n<1K
---

<p align="center">
  <img src="https://huggingface.co/datasets/csoai/brand-assets/resolve/main/csoai-banner-1280x256.png" alt="Council of AI (CSOAI)" width="100%">
</p>

# GSPC Measurement Grid — every dimension crossed, every cell stateful (CC0)

The coverage lattice of the GSPC live loop: axis × framework × provision × industry × jurisdiction × deadline cells, computed from estate artifacts. States only — never scores, never a composite.

Today: 204 cells — 26 provision×axis MAPPED · 126 EU AI Act GPAI provisions (1 WIRED / 11 PARTIAL / 114 UNMEASURED) · 29 axis×industry demand pairs · 23 regulator doors · 34/34 axes measured.

Schema: `csoai.measurement-grid/0.1`. Rebuilt every cycle by the open builder (stdlib Python). Verify every underlying measurement free at https://councilof.ai/gspc-verify

<!-- csoai-card-fixes:start -->

## Limitations

**Measurement is not certification.** Values in this repository are measurements recorded by Council of AI (CSOAI Ltd) under the method, instrument version and observation date stated in each file. They are not a certification, audit opinion, conformity assessment or legal determination (including under the EU AI Act). Results depend on the instrument version, the sampled items and the date, and a re-measurement can change them. Repository updates and download counts are not new measurements.

## Citation

```bibtex
@misc{csoai_gspc_grid_2026,
  title        = {GSPC Measurement Grid — the coverage lattice (CC0)},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  howpublished = {\url{https://huggingface.co/datasets/csoai/gspc-grid}},
  url          = {https://huggingface.co/datasets/csoai/gspc-grid}
}
```

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.

<!-- csoai-card-fixes:end -->
