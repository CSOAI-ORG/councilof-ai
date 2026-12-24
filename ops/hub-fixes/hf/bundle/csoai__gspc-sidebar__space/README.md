---
title: GSPC Sidebar
emoji: 📏
colorFrom: gray
colorTo: blue
sdk: static
pinned: true
license: cc-by-4.0
---


<p align="center">
  <img src="https://huggingface.co/datasets/csoai/brand-assets/resolve/main/csoai-banner-1280x256.png" alt="Council of AI (CSOAI)" width="100%">
</p>

# GSPC Sidebar — live measurement for humans in the loop

A single-file embeddable widget: live GSPC board totals, the hive security ratchet,
and the benchmark suite — for humans in the loop inside any AI platform.

**Embed anywhere** (ChatGPT-canvas-style artifacts, Claude artifacts, any web page, Notion, etc.):
```html
<iframe src="https://csoai-gspc-sidebar.hf.space" width="440" height="720" frameborder="0"></iframe>
```

**MCP for agents**: the 52-tool measurement MCP lives at https://councilof.ai/mcp
(free verify, signed cards, evidence bundles, HITL queue).

Live endpoints used: councilof.ai/api/gspc · csoai/hive-security-daily ledger.
Failures render as UNCHECKABLE — never silently dropped. Measurement, not certification.

<!-- csoai-card-fixes:start -->

## Citation

```bibtex
@misc{csoai_gspc_sidebar_2026,
  title        = {GSPC Sidebar — live measurement for humans in the loop},
  author       = {{CSOAI Ltd (Council of AI)}},
  year         = {2026},
  publisher    = {Hugging Face},
  howpublished = {\url{https://huggingface.co/spaces/csoai/gspc-sidebar}},
  url          = {https://huggingface.co/spaces/csoai/gspc-sidebar}
}
```

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.

<!-- csoai-card-fixes:end -->
