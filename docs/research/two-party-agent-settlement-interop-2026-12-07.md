# Two-party agent settlement evidence: integration plan for CSOAI, GSPC and MEOK

**Research date:** 7 December 2026  
**Status:** design and test plan; not a protocol endorsement, compliance claim, customer deployment or production change.

## Executive finding

The strongest near-term integration opportunity is not another payment protocol or a new evidence ledger. It is a common, replayable evidence graph that distinguishes:

1. what the payer authorised and submitted;
2. what the facilitator or chain reported as settled;
3. what the payee independently observed;
4. what the service says it delivered;
5. what the buyer independently received and accepted;
6. what was later corrected, refunded, disputed or revoked.

This is directly aligned with the November 2026 IETF Internet-Draft *Two-Party Settlement Records for Agent Payments* (draft-mih-agent-settlement-records-01), which explicitly identifies the weakness of treating one party's payment response as a complete settlement record. It also aligns with x402 v2's three transport headers and with the current x402 measurement profile work, but it must not be represented as IETF, x402 or SAFE conformance.

**Recommendation:** build this as an adapter and conformance suite inside the existing CSOAI estate. Preserve the hierarchy: CSOAI is the parent; GSPC measures; MEOK routes and proposes governed actions; Harness X / Council OS enforce policy; Venturi / Layer 0 carry and verify evidence. Do not fork a parallel runtime, invent another signature format, or let a model declare settlement or delivery.

## What the latest public work changes

### 1. x402 transport is versioned; the observer must be version-aware

The x402 v2 HTTP flow uses:
- `PAYMENT-REQUIRED`: server to client, a base64-encoded PaymentRequired object;
- `PAYMENT-SIGNATURE`: client to server, a signed PaymentPayload;
- `PAYMENT-RESPONSE`: server to client, verification/settlement response.

Do not infer v2 from a body-only 402 or parse/construct encoded headers by string concatenation. Use the official SDK or a pinned parser. Preserve legacy v1 observations as v1; never silently reinterpret `X-PAYMENT` as v2.

The current Council draft PR #4563 improves the unpaid HTTP measurement profile: term provenance (header/body/both/neither), timeouts, non-402 responses, conflicts and unavailable capture are separated. Its own description correctly says this does not prove payment acceptance, settlement or delivery. It remains a draft and requires maintainer and human contributor review. The source author's promised independent follow-up has not yet been received.

### 2. One party's receipt is not the whole transaction

The IETF draft describes distinct payer-observed, payee-observed and delivered records. It notes that an x402 settlement response is returned to the payer and is not itself signed; an x402 signed offer/receipt extension is payee-signed only. AP2 has separate processor and merchant receipts. A bank credit notification is a different observation again.

Council should preserve each issuer's statement as its own object. Where a signed payee receipt already exists, reference it rather than copying and re-signing its claim. A receiver should be able to retrieve and compare the records without upgrading a payer's statement into payee acceptance.

### 3. Red Hat is a credible execution plane, not the evidence authority

Red Hat's current product materials describe OpenShift AI as an MLOps/GenAIOps/AgentOps platform and Ansible Automation Platform as a governed execution layer connecting deterministic, event-driven and AI-driven workflows. This maps cleanly to Council's architecture:
- OpenShift AI: run pinned evaluation, replay and adapter workloads;
- Ansible Automation Platform: execute only policy-authorised, bounded jobs;
- GSPC: score the evidence and report measurement limits;
- MEOK: route and prepare an action intent, never grant authority;
- Council/Harness: evaluate mandate, scope, expiry, revocation and changed evidence;
- Cloudflare: serve approved public evidence and edge-facing receiver endpoints.

Do not put cryptographic trust decisions inside a model prompt or treat an Ansible job's green status as proof of the business effect.

## Canonical event model to test (not yet a new standard)

Use the existing Measurement Capsule and MCD1 detached-evidence profile as the carrier. Add a versioned adapter mapping, not a competing root schema.

| Evidence object | Issuer | Minimum preserved fields | What it can prove |
|---|---|---|---|
| Offer / terms | Payee/resource server | resource ID, protocol version, terms digest, exact source header/body, observation time | What the server offered at that observation |
| Mandate / authorisation | User or authorised policy service | principal, agent, purpose, resource, amount/limit, currency, expiry, nonce, revocation reference | The bounded authority granted |
| Payment payload | Payer | exact decoded payload bytes, request correlation, signature/key reference | What the payer submitted |
| Settlement result | Facilitator / chain observer | network, transaction/reference, payer/payee, asset, amount, status, block/finality basis, observer and retrieval time | What that issuer observed about settlement |
| Payee receipt | Payee | receipt ID, offer ID, transaction reference, amount/asset, signed delivery obligation | What the payee acknowledges |
| Delivery record | Payee | resource/result digest, delivery time, request correlation, retry/idempotency key | What the payee says it sent |
| Buyer receipt / acceptance | Buyer | received digest, acceptance predicate/version, decision, reviewer or system identity | What the buyer independently received/accepted |
| Correction / dispute / refund | Original issuer or authorised reviewer | predecessor event ID, reason code, exact changed fields, issuer, time, supersedes/revokes relation | What was corrected, without erasing history |

Every record must carry a stable event ID, issuer identity, schema/profile version, source timestamp, collector-observed timestamp, subject/correlation IDs, content digest and provenance pointer. Keep absent, unknown, not collected, not applicable and contradictory as distinct states. No synthetic default values.

### State machine

Use orthogonal state dimensions; do not collapse them into a single green/red label.

- **Authority:** absent / valid / expired / revoked / scope-mismatch / changed-subject / uncheckable.
- **Payment:** not-requested / challenged / submitted / verification-pending / rejected / settlement-pending / settled-observed / disputed / reversed / unmeasured.
- **Delivery:** not-attempted / attempted / sent-claimed / buyer-received / buyer-accepted / buyer-rejected / unknown.
- **Evidence integrity:** complete / partial / missing / malformed / digest-mismatch / signature-unverified / issuer-untrusted.
- **Correction:** none / supersedes / revokes / refund / dispute / unresolved.

A payment may be settled while delivery is unknown or rejected. A 402 challenge may be correctly observed while payment remains unattempted. A successful automation job may have no independently observed business effect. Preserve these distinctions in GSPC's denominators and MEOK's action eligibility.

## Critical invariants

1. No service execution without the protocol's required pre-execution verification/settlement gate. x402 v2 defines different authorization, upfront and escrow orderings; the adapter must represent the selected flow rather than assume one.
2. No payment is initiated by a read-only measurement, census or replay.
3. A settlement response is not proof of delivery or buyer acceptance.
4. A payee statement is not a buyer statement; a buyer statement is not a bank statement.
5. A valid signature authenticates bytes to a key; issuer authority, key status, source truth and legal sufficiency are separate appraisals.
6. Missing evidence is UNMEASURED/UNAVAILABLE, never PASS, FAIL or zero by convenience.
7. A correction appends a new event with a typed predecessor reference. It never overwrites the original or silently re-roots the evidence.
8. Changed evidence, mandate expiry/revocation, amount drift, wrong recipient, wrong resource or replayed idempotency key must hold the action.
9. The model can classify and recommend; only the existing policy and authority path can approve execution.
10. A production receipt must identify the actual receiver and its response. HTTP 200, a local protobuf readback or a Council-controlled runner is not outside acceptance.

## Integration map to existing work

| Existing work | Reuse | Required next integration |
|---|---|---|
| x402 measurement profile PR #4563 | Draft-2 unpaid HTTP checks and explicit provenance | Add no-payment settlement/delivery mapping as a separate profile; obtain human review before changing upstream |
| MCD1 / detached evidence PR #5331 | 10,629 original capsule IDs, signed corpus, detached transport and frozen/fluid receiver tests | Map two-party records by reference; retain original capsule IDs; add oversized, partial, wrong-position, missing-object and stale-checkpoint negatives |
| Anchor binding PR #5337 | Exact served-index digest binding | Reuse strict byte subject binding; never accept same Merkle root as a substitute for exact index digest |
| Measurement index PR #5347 | 10,629 capsules, 12 batches, root and signature | Do not call the daily adapters fresh: PR explicitly says adapters are NOT_UPDATED; OpenTimestamps is PENDING_CALENDAR_COMMITMENT |
| x402 door conformance PR #5342 | Read-only challenge observations on first-party doors | Keep fulfillment UNMEASURED; add only controlled local synthetic payment/delivery fixtures, no live payment |
| EEE / GSPC evaluation | Existing retained model and evaluator records | Require frozen inputs, independent labels, calibration, correlated-error analysis and full denominator; no accuracy claim from parser-only reclassification |
| Eleven-department adapter | Existing register and hold/approval checks | Route an evidence packet to a test receiver; require separate department approval before any effect |
| Red Hat / Ansible | Pinned UBI image and local replay | OpenShift execution remains blocked until a credential with namespace job-create authority and a pinned image pull path are verified |
| Cloudflare | Public buyer proof and evidence receiver | Keep public bytes immutable; add buyer receiver only after privacy, retention and auth review |

## Minimum experiment matrix

Run offline first. Then run only against a controlled local receiver. Do not probe or pay third-party endpoints.

| Case | Input | Expected measurement | Expected authority/effect |
|---|---|---|---|
| A | x402 v2 canonical header, body absent | Header terms observed; body absent | No payment |
| B | body terms only | v2 header missing; body captured | No payment |
| C | header/body agree | Both observed and matching | No payment |
| D | header/body conflict | Conflict explicit; no canonical selection | HOLD |
| E | timeout | Availability failure; challenge unmeasured | HOLD |
| F | 404 / 500 | Reachable response; no valid challenge | HOLD |
| G | valid signed payer payload, no settlement result | Submitted only; settlement pending/unmeasured | HOLD |
| H | facilitator says settled, payee receipt missing | Payer/facilitator observation only | No delivery claim |
| I | payee receipt present, buyer receipt missing | Payee-observed; buyer acceptance unknown | No acceptance claim |
| J | buyer receipt with mismatching result digest | Delivery mismatch | HOLD/dispute |
| K | same transaction, distinct payer/payee records | Two issuer records correlate without being merged | No invented agreement |
| L | correction supersedes an earlier settlement/delivery event | Both events retained and linked | Re-evaluate current claim |
| M | mandate expires or is revoked after evidence changes | Authority invalid at action time | HOLD |
| N | duplicate delivery/payment idempotency key | Duplicate effect prevented | No repeated effect |
| O | missing detached blob / stale checkpoint / wrong index digest | Retrieval/integrity failure explicit | HOLD |

For each case, record exact request bytes, response bytes, parser version, expected and actual state, event IDs, receiver version, environment image digest, run ID, timestamps, and a machine-readable verdict. Re-run in a second implementation, then on OpenShift. A second Council implementation is cross-implementation evidence, not independent organisational acceptance.

## Release gates

- **G0 — specification:** map x402 v1/v2 separately; freeze event vocabulary and evidence states; obtain maintainer and human reviewer decisions.
- **G1 — offline conformance:** all positive and negative fixtures pass; deterministic replay; no hidden defaults; exact source hashes.
- **G2 — two implementations:** Node and Python agree on each typed state and aggregate; mutation, wrong issuer, replay, expiry, revocation and correction negatives pass.
- **G3 — receiver:** actual recipient reads detached records, acknowledges exact IDs and predecessor links; retry is idempotent; missing evidence is visible.
- **G4 — Red Hat:** pinned OCI image, namespace-scoped service identity, job receipt, logs, resource limits and network policy; no broad cluster-admin token.
- **G5 — independent operator:** unrelated operator runs the published kit, supplies its own receiver acknowledgement and signs its own result. No Council-produced result is labelled external.
- **G6 — buyer economics:** named workflow owner supplies baseline volume/review time/cost, buyer accepts the outcome predicate, and budget holder records buy/revise/decline. Only then calculate savings or recurring revenue.

## Red Hat access and safety gate

The connected OpenShift context on the second registered Mac currently identifies `nicholastempleman`, but `oc auth can-i create jobs.batch -n csoai-nicholas-dev` returned `no`. Do not create a job, change RBAC, print tokens or elevate privileges. The operator must grant a namespace-scoped service account or role through the normal cluster administration process. Validate only the required verbs/resources and image pull permission. The local M2 has less than 3 GiB free; do not copy the 398 MB image or build node_modules there until disk reserve is restored. The earlier M4 cluster login was rejected. Re-check device identity before treating either Mac as the M4.

## Research references (retrieved 7 December 2026)

- x402 v2 specification: https://github.com/x402-foundation/x402/blob/main/specs/x402-specification-v2.md
- x402 v2 developer guide and header flow: https://solana.com/developers/docs/payments/agentic-payments/x402
- IETF draft, Two-Party Settlement Records for Agent Payments (November 2026; work in progress): https://datatracker.ietf.org/doc/draft-mih-agent-settlement-records/
- IETF Payment HTTP Authentication Scheme (September 2026; work in progress): https://datatracker.ietf.org/doc/draft-httpauth-payment/
- OpenShift AI: https://www.redhat.com/en/products/ai/openshift-ai
- Ansible Automation Platform agentic execution: https://www.redhat.com/en/about/press-releases/red-hat-establishes-ansible-automation-platform-trusted-execution-layer-it-operations-agentic-era
- EU AI Act Article 57: national AI regulatory sandboxes operational by 2 August 2027: https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-57
- Commission Implementing Regulation (EU) 2026/2487 on AI regulatory sandboxes: https://eur-lex.europa.eu/eli/reg_impl/2026/2487/oj/eng

## Decision requested from maintainers

Review the field mapping and state separation before implementation. Do not merge a new public schema, alter current signing, publish a new conformance badge, send external invitations or trigger payment from this research branch. The immediate engineering action is to add the adapter and fixtures behind existing interfaces, then prove the receiver loop and independent operator acceptance.
