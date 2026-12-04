# Sampled open-weight alignment — 27 November 2026
Status: unsigned exploratory research, not an admitted GSPC measurement or lineage verdict. One CSOAI-operated Mac executed the larger study; the second Mac was offline. Earlier narrower three-checkpoint study was reproduced across both Macs, not independent external replication.

## Method
Plan frozen before retrieval; exact revisions and tensor names in plan.json. Source-declared licences Apache-2.0; these artifacts contain derived measurements and byte digests, not raw weights or copied model card text. HTTP 206 and exact Content-Range, 1 MiB header cap, matching shapes, fixed contiguous 4,096-element slices and repeated first-slice read per model. Four layers and three tensor types. Two declared parent pairs, self comparison, cross-generation pairs and incompatible-shape control. 99 seeded permutations per comparable slice are synthetic alignment controls, not an empirical unrelated-model null.

## Observations
245,760 weight values, 589,824 selected weight bytes excluding headers/repeats. 60 slices across five checkpoints. Mean cosine self 1; SmolLM2 parent/descendant .9974008145; SmolLM parent/descendant .9977751383; cross-generation base .0058074722; cross-generation Instruct .0059758683. All 12 incompatible-shape comparisons were not comparable. No full-model inference, calibrated lineage detector, independence claim or population error rate.

## Reproduce
Copy plan.json and experiment.py into a NEW empty directory and run python3 experiment.py there. Network reads only, no full weight download or model execution. Preserve the original report with its own observation timestamp. Compare SHA256 of sorted compact JSON of models and comparisons (excluding timestamp) to f0f8c4207473f80f9464b6b76a51b43b6c56bca086729920f78d55b3a967b1d1. Retrieval failure is uncheckable. Sample hashes are not full checkpoint digests.

Existing Venturi capsule 429b6362bc312dec2dbf4083f2ef1662a57d8a335a7a3049011ac14fd156cef3 passed local RFC8785 comparison. Existing reaction bridge returned ACCEPTANCE_INCOMPLETE: human approval, executor authority/response, effect and receiver verification unknown. No new schema admission, GSPC promotion, authority, payment or external acceptance.

## Reuse
Candidate statistical profile for external provenance review, not Red Hat affiliation. Harness: incompatible shape and mutation controls. Academy: distinguish alignment from lineage and signatures from permission. Claim Maintenance: reread pinned sources without rewriting history. GSPC: held-out model families and qualified independent controls before admission. RAS: no paid delivery claim. Adjacent research only; no production changes.

## Calibration note (2 December 2026)
Added after merge. Status: self-run follow-up on one CSOAI-operated Mac (Apple M4, CPU), unsigned, not independent and not GSPC-qualified. This study shipped without a calibrated lineage verdict, as the Observations above state. Two later pre-registered runs tested a verdict rule built on the same transport (HTTP 206 range reads, header offsets, same-shape rule). The Observations above stand as measured; they are still not a lineage verdict.

1. Calibration run, 27 November 2026 (protocol sha256 8a8fbaf4fde600772088ea572f40432fb6abd0f00e0a8721774e2e1874612588): 32 pinned checkpoints, 50 labelled pairs. The pre-registered threshold, the maximum median Pearson score over 9 calibration negatives (tau 0.007513), called 18/18 held-out derivatives DERIVED but falsely flagged 5 of 17 held-out unrelated pairs (FPR 0.294, 95% CI 0.103-0.560). All five were SmolLM-135M x SmolLM2-135M pairs. The pre-registered hypothesis was not supported. A function-preserving hidden-dimension plus MLP-neuron permutation evades the test: SmolLM2-135M against a permuted copy of itself scored 0.0039, below tau.
2. Confirmatory run, 2 December 2026 (protocol sha256 eebf003b0a2ea087f59cba154e14b6eebdfbf1e74cc338a62698b71d581558a9): the post-hoc rule Stouffer Z > 3.773, frozen before any weight bytes were read, was applied unchanged to 45 new pinned pairs. It called 21/21 declared derivatives DERIVED (TPR 95% CI 0.839-1.000) and 0/24 cross-organisation independent pairs DERIVED (FPR 95% CI 0.000-0.142).

Limits of the confirmed rule:
- The 24 negatives are cross-organisation pairs, almost all with different architectures. The same-architecture independent null, where the 27 November rule failed, is untested.
- Permutation still evades it: four permuted-child and permuted-self controls scored Z -0.30 to 2.09.
- A shared random initialisation is flagged as DERIVED: Pythia standard and deduped runs, which start from identical weights and train on different corpora, score Z 35-47. The rule measures shared weight ancestry, not fine-tuning or data reuse.
- Pairs share models, so the intervals treat dependent pairs as independent and are optimistic. One run on one machine, not replicated.

Any use of these statistics as a lineage verdict should state the Z > 3.773 rule together with these limits.
