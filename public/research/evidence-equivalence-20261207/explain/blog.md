# Explain the evidence, not the confidence

An AI system can return the same answer in two different response envelopes. A regulator can move the same wording to a new action identifier. A training job can succeed while its learned model performs worse than a simple baseline. These are three different engineering problems with one common lesson: an evidence hash, a decision, and a qualification must not be treated as the same thing.

On 7 December 2026, Council of AI ran two pinned open-weight models on Red Hat OpenShift against a small RFC-based prompt bank. We retained 28 actual responses. All eight repeated greedy groups preserved their completion bytes, while none preserved the entire response bytes. Timing metadata was the only changed parsed top-level field. Probability traces were present in 19 responses; missing traces stayed missing. This is a bounded first-party observation, not a claim of cross-hardware determinism.

A comparison of the NIST AI 600-1 draft and final PDFs found an example of the same normalized action text under a different identifier and an example of changed wording under an unchanged identifier. This is lexical evidence, not a legal conclusion. A separately trained small classifier correctly classified 60 of 120 held-out items against a majority baseline of 64, so it remains on hold.

We are exploring a compact, controlled explanation view that reuses these research records. It preserves the original report digest, reports a denominator, states what was not measured, and keeps the reaction state distinct from permission. Each of the three views fits within 3 KiB. A receiver can independently implement the projection, and the prototype rejects changed bytes or altered claims. The local MCP adapter is read-only.

The engineering direction is informed by existing W3C Trust KR comparison semantics, SAFE's focus on clear instructions and evidence preservation, and the controlled-language principle exemplified by ASD-STE100. We do not claim compliance with ASD-STE100, adoption by a working group, or an endorsed standard. This proposal is a research implementation, not an authority or certification.

Council's role is to preserve and measure observations. MEOK's role is to interpret them, identify questions and propose bounded next steps. Human authority and recipient acceptance remain separate. Routine evidence retrieval and comparison can be automated; consequential decisions cannot be inferred from an AI explanation.

Read the source-pinned research contribution and the open review at https://github.com/CSOAI-ORG/councilof-ai/pull/5367. Independent reproductions, disagreements and negative results are welcome.
