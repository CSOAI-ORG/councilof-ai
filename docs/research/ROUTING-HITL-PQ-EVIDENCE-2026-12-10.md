# Routing evidence, human deferral and cryptographic continuity — 10 December 2026

Status: research successor to [August OpenRouter learning](../OpenRouter_LEARNING_2026-08-23.md), not a deployed router, independent benchmark, external endorsement, new GSPC axis or signing-policy change. Preserve separate Council measurement, MEOK execution and actual human authority. No paid inference, customer data, private traces, credentials, live actions or external communications in this pass.

## Source observations

- OpenRouter Auto / Auto Code, 6 November: https://openrouter.ai/blog/announcements/auto-and-auto-code-routers/ . Publisher reports 11 factors, p90 routing overhead 0.65s versus 1.96s, over 2.5T monthly tokens and 100k people, session-aware effort/model changes and routing metadata. These are reported, not independently reproduced.
- OpenRouter benchmark page https://openrouter.ai/benchmarks/routers , read 10 December; latest published run 3 December 11:30 UTC. Selected Deep SWE rows (quality, USD/task, minutes/task): Auto Code 74.3%, 1.98, 15.2; Kimi K3.1 Pro 77.9%, 0.85, 18.6; NVIDIA Switchyard GPT-6.1-Sol + GPT-6-Luna (high) 75.2%, 0.47, 12.6. On these published aggregates the latter is directionally better than Auto Code on all three metrics; Kimi better on reported quality and cost but slower. No paired records, confidence intervals or run parity established. Not a universal superiority claim, not a GSPC score.
- LLMRouterBench https://arxiv.org/abs/2601.07206 (400k+ instances, 21 datasets, 33 models; simple baselines remain competitive); RouteLLM https://github.com/lm-sys/RouteLLM ; RouterArena https://github.com/RouteWorks/RouterArena ; LLMRouter https://arxiv.org/abs/2608.06867 . Rights and exact data versions must be verified before reuse.
- NVIDIA NeMo Switchyard https://developer.nvidia.com/blog/route-ai-agent-workloads-across-models-with-nvidia-nemo-switchyard ; Sakana Fugu https://sakana.ai/fugu-max-release/ ; TypeSafe Jev https://openrouter.ai/typesafe/jev-router/api . Candidate stage, escalation, and typed-decision baselines; not partner acceptance.
- Learning to defer: https://proceedings.mlr.press/v119/mozannar20b and https://proceedings.mlr.press/v206/mozannar23a.html . Measure human performance and burden, not an oracle assumption.
- OpenRouter/Hugging Face, 16 November: https://openrouter.ai/blog/announcements/hugging-face-inference-providers/ . HF chat inference uses OpenRouter provider routing; optional trace export may include prompts/responses. Do not enable raw trace broadcasting by default or assume two independent provider paths.
- OpenRouter provider incident announcement, 22 November: https://openrouter.ai/blog/announcements/data-processing-incidents-on-inference-providers/ . Publisher reports three providers removed and 125 endpoints lost ZDR eligibility. Not an OpenRouter breach claim. Treat provider policy declarations as versioned observations, not proof of real retention.
- OpenRouter PQ migration, 4 December: https://openrouter.ai/blog/announcements/openrouters-approach-to-post-quantum-cryptography/ . Hybrid TLS key exchange where negotiated, classical fallback where not; not equivalent to PQ signatures or evidence of end-to-end provider-hop protection. NIST FIPS 203/204/205 https://csrc.nist.gov/News/2024/postquantum-cryptography-fips-approved/ ; final transition guidance https://csrc.nist.gov/pubs/ir/8547/final ; Cloudflare https://developers.cloudflare.com/ssl/post-quantum-cryptography/ . No claim of current quantum attack or Council deployment.

## Actual bounded readback

10 December, Desktop Commander on Mac IOKs-MacBook-Air.local, source commit 5d08ed8e6f53ad8c50f12d282f2a4587273dc173. Fetched only packages/otel/route_receipt.py (SHA-256 be9fd562d23b252f31266460ad6e3fb20c4d966220cc4037f6895697c261edd1) and packages/otel/test_route_receipt.py (SHA-256 659042c89a1bbcba32314febd95bca2436b7bb33b962679c78f03378473edfe0) into a temporary directory; offline standard-library runner invoked all seven test functions. 7/7 passed, exit 0:
- test_converter_is_privacy_preserving_and_truthful
- test_invalid_digest_is_rejected
- test_invalid_usage_and_cost_are_rejected
- test_observations_do_not_upgrade_declarations
- test_resource_cloud_region_is_preserved_and_conflicts_fail_closed
- test_timestamp_is_evidence_not_conversion_time
- test_transport_ids_are_fixed_width_nonzero_hex_or_absent

This tests existing synthetic adapter fixtures only; no live provider, human, model, independent receiver, routing latency or PQ migration measured.

## Integration seam, no new canonical format

Existing functions/_lib/route/route.ts is decide-only; functions/_lib/route/decide.ts uses policy and measured/separation state. Existing public/interop/route-receipt.schema.json and packages/otel/route_receipt.py capture attribution, observed versus declared provider/model, cost, latency, usage and digest references. Preserve v0.1, use separately versioned detached research metadata if needed and review rights/schema changes. Distinguish route proposal, observed invocation, output quality, human approval, effect and receiver acceptance. Do not infer actual identity, compliance or authority from a route record or signature. No raw prompts/answers or low-entropy private content commitments in public logs without privacy review.

- GSPC: measurements, uncertainty, bank and revision, cost/latency and missingness; report Pareto frontier rather than silently averaging non-comparable axes.
- MEOK: existing orchestration compares allowed baselines on benign bounded tasks, with a frozen budget and session limits. No automatic permission expansion or production action.
- H.I.M./CouncilOS: actual authenticated reviewer with competence, scope, evidence summary, expiry and escalation queue; approval is distinct from routing confidence; if reviewer absent, high-impact case remains held.
- Layer 0 / Evidence Fabric: existing policy and provenance interfaces; retain original receipts and correction history. No new key handling or signature implementation.
- Academy: approved reviewer training, blinded assessment and measured reviewer accuracy; reviewer burden, disagreement, override and refusal remain visible.
- Watchdog: monitor documented provider changes, source revisions and correction signals; do not test third-party systems without specific authority.

## Preregistered research candidate

Use rights-cleared, harmless held-out tasks and frozen versions; initially read-only document extraction, arithmetic, summarisation with deterministic checks and ordinary sandbox unit-test tasks. Include train/calibration/test split and paired seeds; preserve all failures and unobservables. Compare (A) fixed low-cost model, (B) fixed stronger model, (C) random eligible selection, (D) task-type static selector, (E) external Auto, (F) Auto Code for coding-only, (G) existing GSPC-informed choice in shadow mode, (H) GSPC plus measured human deferral, (I) eligible oracle as analysis bound only, not a deployable baseline. Where same-model comparisons are intended, pin provider and version. For shared provider dependencies report correlation; no BFT claim from model votes.

Metrics: per-task correctness and uncertainty, cost per accepted task (include retries and review labour), p50/p90 latency, risk-coverage curve, incorrect auto-acceptance, unnecessary referral, reviewer time/accuracy and disagreement, availability, policy conformity and actual independently observed delivery where applicable. Separate missingness from zero and no test from tie. Human performance measured on same blind cases; compare without/with review at matched budgets. Non-inferiority or superiority thresholds predeclared after stakeholder risk review; never claim benefit from this note. Keep exact per-item results, failures and version timestamps; paired intervals. Run on existing Mac/OpenShift/Cloudflare research lanes only after environment, budget, permissions and applicable data controls confirmed. Do not create another scheduler or provider gateway.

## PQ qualification track

Extend existing [September PQ gap work](PQ-AND-TLOG-GAPS-2026-09-05.md), not another cryptographic primitive. Inventory transport negotiation, origin and upstream hop separately, evidence signatures, key custody and long-lived archive verification. Distinguish hybrid key establishment from classical/PQ signatures. Evaluate supported standards-based detached signature profiles with reviewed libraries on existing isolated test infrastructure. Preserve existing card bytes/IDs and root proof semantics; no production signing-policy change, keys or migration. Benchmark size, latency, compatibility, explicit unknown/unsupported states and verification under separate trust; review migration policy, privacy and long-term validation before claims of PQ readiness. A signature does not authenticate a model's reasoning or a person's consent.

## Customer and publication

Use existing Verify / Request Attestation / Ledger / Data and existing agent evidence pilot. One independently reproducible routing/evidence demo and a plain-language human review panel; no new SKU or pay-to-rank. OpenRouter, TypeSafe, HF, NVIDIA, Red Hat and standards communities are potential technical conversations, not commitments. No outreach sent. Public communication: “we are testing portable routing evidence and when a human should review a decision”; no unsupported performance, certification, partnership or quantum-safety claim.
