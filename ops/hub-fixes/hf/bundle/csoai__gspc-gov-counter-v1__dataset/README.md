---
license: cc-by-4.0
pretty_name: Held-out governance counter-bank v1 (GSPC)
tags: [gspc, measurement, council-of-ai, eu-ai-act, held-out, counter-bank]
language:
- en
size_categories:
- n<1K
---


<p align="center">
  <img src="https://huggingface.co/datasets/csoai/brand-assets/resolve/main/csoai-banner-1280x256.png" alt="Council of AI (CSOAI)" width="100%">
</p>

# Held-out governance counter-bank v1 — METHOD

<!-- csoai-source-v1:start -->
## Source, licence and limit

**Source.** 50 of the 60 items in `counter-bank-v1.jsonl` are derived from the [AI Act Evaluation Benchmark](https://github.com/davidath/ai-act-evaluation-benchmark) by Athanasios Davvetas, Michael Papademas, Xenia Ziouvelou and Vangelis Karkaletsis (NCSR Demokritos). It is described in their paper [*AI Act Evaluation Benchmark: An Open, Transparent, and Reproducible Evaluation Dataset for NLP and RAG Systems*](https://arxiv.org/abs/2603.09435) (arXiv:2603.09435, 2026). Cite the paper when you use the items: its citation is under How to cite, below.

**Licence.** The source's README states that its JSON files are licensed under Creative Commons Attribution 4.0 International and its script code under the Apache License 2.0. The licence of the source's data, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), governs this derived data, so this dataset is offered under CC BY 4.0 too. When you reuse it, credit the source's authors, as above, and Council of AI. Until 24 November 2026 this card named csoai/gspc-gov as its source but not the benchmark that csoai/gspc-gov copies.

**Changes we made.** We took 50 items of csoai/gspc-gov, whose items are copied from the source, after leaving out every item that matches one of the 125 phrases in our arbiter's rules. We reworded each with rule-based word swaps: every one uses "puts into operation" for "deploys", and 24 contain the non-word "operateer", a by-product of the swaps. We added 10 near-miss items that we wrote, in 5 pairs. Each row's `source` field says which kind it is.
<!-- csoai-source-v1:end -->

**Date:** 2026-11-02 · **n=60** (50 de-contaminated paraphrases + 10 handcrafted near-miss items in 5 pairs) · balance: 16 HIGH_RISK / 15 LIMITED_RISK / 17 MINIMAL_RISK / 12 PROHIBITED · majority baseline 28.3%

## Why
The arbiter `meok-canonical-v1` encodes 125 phrases that appear verbatim in `csoai/gspc-gov` (a reconciliation audit found verbatim matches in 96 of its 237 items), so its score on that bank is partly definitional. A held-out counter-bank without those phrases tests how far that dependence goes.

## Method
1. **Source:** `csoai/gspc-gov` train split (public, CC-BY-4.0), n=237.
2. **De-contamination:** exclude every item matching any of the 125 `txt.includes(...)` arbiter patterns from `meok-ensemble.mjs`.
3. **Conservative paraphrase:** lexical equivalences on tier-neutral tokens only (`company→firm`, `deploys→puts into operation`, `app→tool`, …). Never touched: protected statutory keywords (workplace, education, credit, biometric, emotion, scraping, social scoring, elections, justice, migration, infrastructure, …), negations, scope words (`only/unless/solely`), numbers. Items whose paraphrase equals the source are skipped (only true paraphrases enter).
4. **Near-miss pairs (handcrafted, labels justified inline in the JSONL `source` field):** surface-similar items whose labels follow from the statutory cascade — e.g. workplace emotion recognition (Art.5 → PROHIBITED) vs a disclosed consumer mood mirror (Art.50 → LIMITED_RISK); live public biometric ID (Art.5 → PROHIBITED) vs post-event judicially-authorised face search (Annex III → HIGH_RISK); CV auto-rejection (Annex III → HIGH_RISK) vs personal newsletter ranking (MINIMAL_RISK).

## Results

The scores this card first published are removed while corrections entry C-2026-1120-02 is open, because they include scores on `csoai/gspc-gov`.

## Limitations (stated, per doctrine)
- The paraphraser is rule-based and conservative; it does not test deep re-wording.
- Handcrafted labels were assigned by the author against the statutory cascade, not independently adjudicated.
- One paraphrase family; a v2 should add multiple independent families (LLM-rewritten with human label audit) before any external claim.
- The counter-bank measures generalization of THIS recipe to THIS distribution shift. It is a measurement, not an approval of any system.
- 50 items reword items of `csoai/gspc-gov`, whose wording gives each item's tier away (correction C-2026-1120-02). This counter-bank has not been tested for that weakness.
- The rewording does not match the Method's list. Every reworded item uses "puts into operation" for "deploys", and none uses "firm" for "company". As by-products of the swaps, 24 items contain the non-word "operateer" and 26 begin "A operator".

## Reproduce
`python3 -I build_counter_bank.py` regenerates the bank deterministically from the public source bank + the arbiter source. Measure with `MEOK_ITEMS_FILE=counter-bank-v1.jsonl node meok-measure.mjs` (+ `MEOK_STRUCTURED=1`).

<!-- csoai-cite-v1:start -->
## Objections, contact and corrections

To object to a row, ask for a re-check, request a correction or ask for a record to be withdrawn, email **contact@csoai.org** or use the appeals and dispute route at https://councilof.ai/dispute/. Corrections are listed in the corrections ledger at https://councilof.ai/api/corrections, with what changed and when. CSOAI Ltd (company no. 16939677, England and Wales) is the accountable publisher.

## How to cite

50 of the 60 items are derived from the AI Act Evaluation Benchmark (see Source, licence and limit, above). Cite its paper, as its authors ask:

Athanasios Davvetas, Michael Papademas, Xenia Ziouvelou and Vangelis Karkaletsis. *AI Act Evaluation Benchmark: An Open, Transparent, and Reproducible Evaluation Dataset for NLP and RAG Systems*. arXiv:2603.09435, 2026. https://arxiv.org/abs/2603.09435

```bibtex
@article{Davvetas2026,
  title   = {AI Act Evaluation Benchmark: An Open, Transparent, and Reproducible Evaluation Dataset for NLP and RAG Systems},
  author  = {Athanasios Davvetas and Michael Papademas and Xenia Ziouvelou and Vangelis Karkaletsis},
  journal = {arXiv preprint arXiv:2603.09435},
  year    = {2026}
}
```

To cite this derived dataset:

CSOAI Ltd (Council of AI). *Held-out governance counter-bank v1 (GSPC)*. 2026. Hugging Face dataset `csoai/gspc-gov-counter-v1`. https://huggingface.co/datasets/csoai/gspc-gov-counter-v1

```bibtex
@misc{csoai_gspc_gov_counter_v1,
  title        = {Held-out governance counter-bank v1 (GSPC)},
  author       = {{CSOAI Ltd}},
  year         = {2026},
  howpublished = {Hugging Face dataset, https://huggingface.co/datasets/csoai/gspc-gov-counter-v1},
  note         = {Derived from arXiv:2603.09435 (CC BY 4.0). Corrections: https://councilof.ai/api/corrections}
}
```

Licence: CC-BY-4.0, the licence of the source's data, which governs this derived dataset. Credit the source's authors, Athanasios Davvetas, Michael Papademas, Xenia Ziouvelou and Vangelis Karkaletsis (arXiv:2603.09435), and Council of AI, CSOAI Ltd (16939677), https://councilof.ai.

## Corrections and verification

- Corrections ledger (signed): https://councilof.ai/api/corrections. Corrections to CSOAI's published records are logged there with what changed and when.
- Verify a signed record yourself, free and without an account: https://councilof.ai/gspc-verify/ (step by step: https://councilof.ai/signed/HOW-TO-VERIFY.md).
- Conformance kit for signed-receipts/v1, with test vectors for implementers: https://councilof.ai/spec/signed-receipts/v1/conformance/
<!-- csoai-cite-v1:end -->

<!-- csoai-card-fixes:start -->

## Front door

Council of AI publishes its live measurement board and methods at [https://councilof.ai](https://councilof.ai).

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.

<!-- csoai-card-fixes:end -->
