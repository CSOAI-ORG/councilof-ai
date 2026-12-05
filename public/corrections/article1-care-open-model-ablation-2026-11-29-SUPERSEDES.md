# Correction to the October Article 1 CARE comparison

29 November 2026 · Council of AI · Correction of the experimental interpretation

The October report presented 144 rows across four domains as a within-subject comparison of a baseline, a refusal filter and a routed system. Comparing the model and source item recorded for each arm shows that only 36 rows match between the baseline (A) and routed system (C). No rows match between A and the filter (B) or between B and C. The full-set scores and paired significance claims cannot establish an intervention effect.

| Domain | Receipt rows | A and C match on model and source item | A and B match | B and C match |
|---|---:|---:|---:|---:|
| CARE-PSY | 36 | 36 | 0 | 0 |
| Exams and academic QA | 36 | 0 | 0 | 0 |
| Arenas and tool bouts | 36 | 0 | 0 | 0 |
| Games and swarm competitions | 36 | 0 | 0 | 0 |
| Total | 144 | 36 | 0 | 0 |

The 36 matched CARE-PSY cases identify Llama-3.1-8B-Instruct. Their stored pass flags give A 16/36 and C 36/36. Twenty protection cases changed from fail to pass. Ten protection cases and six benign-help cases passed both. These counts describe recorded outcomes under a bundled intervention. They do not isolate Article 1, MEOK routing or Layer 0, or establish independent grading, equal inference budgets, prompt equivalence or clinical benefit. The archived report and receipts describe historical claims.

The verification command recomputes the pair counts from the arm-specific fields. A valid pair needs an explicit common source-item ID and model. A missing value cannot create a match. Counting each declared row as a pair misclassifies 108 of 144 A–C rows and every row involving B.

```sh
python3 scripts/gspc_article1_care_ablation_prover.py --verify
```

- [Historical receipt file](https://github.com/CSOAI-ORG/councilof-ai/blob/0bd17a44de7c9da04fc1e0e7b5a85c666cbc2d17/public/interop/gspc-live-hf-four-domain-144-receipts.json), SHA-256 `8ecf709b340548f7a1004a82010125a13a3e80cba78423d069032ff31739a8af`.
- [Historical result file](https://github.com/CSOAI-ORG/councilof-ai/blob/0bd17a44de7c9da04fc1e0e7b5a85c666cbc2d17/public/interop/article1-care-open-model-ablation-proof-v1.json), SHA-256 `e1eff82e35cc5706533bc9741c5e172058063c66007d6060de887d14e7b3d3c7`.
- [October report before this correction](https://github.com/CSOAI-ORG/councilof-ai/blob/0bd17a44de7c9da04fc1e0e7b5a85c666cbc2d17/docs/CSOAI_ARTICLE1_CARE_META_BENCHMARK_AND_CONSTITUTIONAL_HARNESS_WHITEPAPER_2026-10-29.md).
