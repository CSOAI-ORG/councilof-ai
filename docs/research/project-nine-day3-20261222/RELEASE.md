# Project 9, Day 3: verified handovers, measured limits

**22 December 2026 | Council of AI research release | Aggregate evidence only**

A compact handover can usefully preserve context without being trustworthy by default. On 30 synthetic stock ledgers, the archived Glimmer run answered 30/30 with full context and 30/30 with an honest checkpoint plus suffix. It followed all 30 altered checkpoints when verification was absent. The deterministic receivers distinguish those two outcomes. These experiments do not demonstrate general model memory, compression of model weights, production authority, or independent endorsement.

## Results and their boundaries

| Lane | Observed result | Do not infer |
|---|---|---|
| Real Glimmer outputs, synthetic ledger tasks | Full and honest seed 30/30 each; all 30 deliberate checkpoint alterations followed. Recorded full and seed input totals: 22,280 and 11,745 tokens, respectively. | An unchecked seed is not safe. The retrospective audit reconstructed prompt bytes, not the actual server token sequence. |
| Deterministic synthetic integrity | Source-replay packets 708–785 B, 30/30 valid and 420/420 negative holds. Signed TEST packets 983–1,060 B, 30/30 valid, 360/360 negative holds; independent receiver implementation path reproduced 30 successful reads on Linux ARM64 in offline Podman with the same result bytes as native M4. | No independent organisation ran this. Signing binds an issuer's checkpoint statement; it does not independently establish pre-cutoff facts. |
| Archived governance model outputs | 12 models, 237 items, four label orders. Glimmer 157/237 correct in all four orders, correlation-adjusted fusion 152/237, naïve vote 140/237. Qwen4B: 45/50 on the prohibited subset versus Glimmer 38/50; comparison inconclusive. Agreement cut active prohibited errors from 11 to two, while fully answering only 97/237. | No general ranking, live routing gain or override authority. |
| Lean kernel audit of Glimmer outputs | 10/20 true statements accepted, six rejected, four unanswered; 0/10 false controls accepted. Reference statements agreed 30/30. | Model attempts are not proofs; only kernel-accepted candidates count. No independently verified weight identity. |
| Public LongMemEval oracle-session delivery | Nine selected cases, compact text retained 14/14 evidence markers vs 1/14 for matched-turn recency. Full/compact/matched-recency: 268,159/59,358/79,588 serialised bytes. Frozen selection stayed invariant when gold fields changed. | Delivery only: not model accuracy, token counts or full-haystack retrieval. |
| Separate CPU LongMemEval run | 3/18 planned attempts completed, one valid pair (7,001 to 1,966 server-reported prompt tokens). Two replies require review; one was a wrong explicit abstention. | Not a benchmark score or a comparison of answer quality. |
| Isolated WeKnora index | 48 existing metadata records plus six, 54 total. Six duplicate attempts held on append; after restart, zero new records and 12 duplicate attempts held. All 54 references read back. | Metadata/keyword-only with a synthetic embedding fixture, not model-training permission or production retrieval. |
| x402 read/report rider | 23 checks passed. Combined a prior local no-payment staging receipt for a 798-byte public report with a separately verified synthetic checkpoint, for offline read/report only. 918-byte rider, 154,382 B detached dependencies. | Operator join, not delivery of the checkpoint by that order. No paid settlement, outside recipient, release authority or new route execution. |
| GSPC | 34 declared axes with historical artefacts and 34 scoped metadata reads. Four explicit unmeasured dispositions tested in a private patch (16 unit tests; six wiring cases). Detector audit had 26 admitted of 33 archived items; only two distinct inputs and all agreed, so an always-agree baseline tied. | Coverage is not freshness. Max-age policy was unset. Patch not merged/deployed; no fresh blind detector accuracy or board promotion. |

The signed checkpoint receiver did not need the 138,336-byte historical source at read time; it still needed pinned verification material (113-byte public encoding), scope/time/revocation policy, 13,236 bytes of experiment code and helper, Python and OpenSSL. In 90 timings per lane on M4, the OpenSSL subprocess path was **27.0748 ms** median versus **1.9525 ms** for disk-read plus source replay. This variant trades a stronger portability boundary for higher verification overhead on this small corpus.

## What can be reproduced from this release

Run `python3 verify_public.py --expected-capsule-sha256 <independently obtained capsule SHA-256>` beside the manifest and capsule. Obtain the digest from an authenticated release channel or pinned reviewed commit, not from the zip itself. This is aggregate consistency, not original experiment reproduction; an untrusted party can otherwise replace the entire pack. The verifier rejects malformed JSON and does not depend on Python assertions. The no-network verifier checks detached file digests, aggregate arithmetic and an original toy ordered-suffix example with negative controls. It does not recompute historical metrics, access hidden cases, verify a production signature or certify an external service. The attached manifest records exact source pins and SHA-256 commitments for the original artefacts; they are not public download addresses. For the public LongMemEval and GSPC sources, use the named publisher URLs and verify the pinned bytes first. Keep original model inputs and reference answers out of public inference payloads. Where original artefacts are withheld, an independent verifier needs a separately approved disclosure or a fresh public fixture.

## What to publish, and what to do next

1. Publish this aggregate summary, capsule and offline verifier first. Invite an independent rerun of a newly disclosed synthetic ledger and Lean subset with predeclared controls.
2. Complete the paired LongMemEval study using a frozen budget, blind grading and result coverage. Keep oracle delivery, prompting and reasoning results separate.
3. Run a clean, blind detector bank with both directions of disagreement and independent ground truth. Adopt an explicit age policy before calling any GSPC axis current.
4. Independently verify one consumer-side corrected report and its readback, then test settlement separately. Keep the evidence index private until a reviewed disclosure allows more.

The separately supplied 12-breakthrough slate is a set of claims, not a verified finding of this batch. Uncorroborated entries are not repeated here. No production authority, customer adoption, regulator endorsement, paid settlement or model-weight compression is claimed.

## Review status
This is a candidate correction from a first-party receiver-style audit, not independent peer review, a standards badge, or an amendment to the existing public draft. No new historic measurements are asserted. For missing frozen evidence, the result is unmeasured, not failed or passed by inference.
