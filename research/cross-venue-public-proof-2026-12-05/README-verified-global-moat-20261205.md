# CSOAI: verified cross-cloud evidence readiness and defensibility
**5 December 2026, UTC · Research-only external-readback audit · DRAFT**

## Result, not a launch claim
The six public Council endpoints were read by separate research execution environments, including one bounded OpenShift Job. That is independently repeatable computation, not proof of continuous publisher freshness, institution authority or production resilience.

**8 December 2026 correction:** The 5 December six-source research receiver measured a root age of 315.05 h and feed age of 39.93 d, but incorrectly described **both** as breaches of the canonical publishing guard. Age alone cannot establish a feed breach. The canonical `scripts/publish-freshness.mjs` compares eligible source events: a fresh 8 December read-only run passed **19/19 offline self-tests**, with **one live failure** (the root was 388.8 h old, exceeding 72 h); the event feed was **QUIET, SOURCE-MATCHED**. The original signed-byte-independent six-source JSON remains unchanged as historical output; its feed `HOLD_STALE` label is now explicitly **superseded** and cannot be treated as a canonical source-aware verdict. Repair only the actual root publication defect through the existing qualified signer/witness and protected release.

## Actual independent execution across infrastructure
- Local M2, Node 22: six bounded HTTPS GETs, all source SHA-256 calculated, 12 source/authority unit tests plus 3 reproducible OpenShift Job-generator tests passed.
- Red Hat OpenShift: a **single manual restricted Job**, name csoai-public-proof-readback-20261205, completed 1/1 in an authorised developer namespace at 02:14 UTC. It used an immutable UBI9 Node 22 image, no service-account token, no writable volumes, 0 retries, 120s active deadline, one-hour TTL and capped CPU/memory. It did not affect Council deployments, financial transactions, people or roots.
- Both venues fetched exactly the same **six Cloudflare-served public source byte hashes**: /root.json, /api/feed.xml, /measurement-capsules/v0.2/index.json, /api/gspc, /api/regulation and /api/hitl. Pinned byte-set fingerprint: 0a6918c18f47a2b6b8dcb164ff38166635369b8e7baab048ec0aa68bab0eae08. This is an unsigned plain digest, **not** an RFC8785 signed capsule, Merkle root, SCITT receipt or independent issuer signature.
- Both historical outputs recorded **HOLD_PUBLICATION_FRESHNESS_OR_SOURCE_SCOPE**. The root HOLD is supported, but the feed's historical `HOLD_STALE` was an **unqualified age-only conclusion**, not a canonical breach. The six-source hash equality remains valid; it does not establish event-source parity. Kubernetes Job completion is not evidence acceptance.

## Public source-state inventory
| Public source | Actual observed evidence | Correct limitation |
| --- | --- | --- |
| /root.json | 452 card hashes, as-of 21 Nov, 315.05 h old; publisher max 72 h | **STALE**, cryptographic signature not independently reverified by this probe |
| /api/feed.xml | Latest dated public item 26 Oct, 39.93 d old in the 5 Dec snapshot | Historical age-only observation, not a policy breach; 8 Dec canonical live check: **QUIET, SOURCE-MATCHED** |
| /measurement-capsules/v0.2/index.json | Index dated 30 Nov, 10,629 capsules, 12 batches, 4.21 d old | HTTP/integrity PASS ≠ current source measurements; per-adapter NOT_UPDATED dates require owner triage |
| /api/gspc | 34 logical axes reported | Axes exist; not proof every axis has independently re-measured all models/data |
| /api/regulation | Verified as of 12 Sep, 84.09 d old | Dated scoped deadlines, not currently applicable global law |
| /api/hitl | Public state readable, execution authority not verified | No actual qualified institution human or witnessed effect from HTTP 200 alone |

### Observed limitations, not operational inventory
- A historical consistency rerun reported 94/94 matching checks against an older capsule index; this supports integrity, not fresh original measurements.
- A 24-task sampled model measure recorded 8 correct, with no established statistically adequate 34-axis model comparison.
- Schedules, cluster details, local storage, authentication state, bucket inventory and operator deployment state are not public research evidence and remain outside this report.

### Release authority (public-safe)
Public Council endpoints were accessed read-only. Internal inventory and local authentication state belong in private owner records, not in this public report. No direct Pages deploy is permitted: `DEPLOY-LOCK.md` makes the protected GitHub Action on master the sole production writer.

## The global moat
1. **Portable evidence contract:** exact subject, publisher, immutable version, time-as-observed and legal effective-time, methodology, evidence/differential and explicit UNCHECKABLE; original Council Evidence Fabric and Measurement Capsules, never a competing incompatible schema.
2. **Independent receivers and refusal tests:** a university, bank, insurer or standard-group member can rerun exact bytes and a negative control without relying on the Council's UI. A Cloudflare-hosted source read on OpenShift is independent **execution**, not independent publishing truth. External acceptance is still required.
3. **Trust boundaries:** source digest, Ed25519 signer, RFC6962 batch proof, SCITT transparency receipt, Bitcoin timestamp, human mandate and observed financial effect must be separately verified. Do not treat one as interchangeable with another.
4. **Dependency-aware correction:** routine block/HTML churn should not queue thousands of humans; meaningful changes to source/legal provision, model, method or contract trigger deduplicated qualified review, preserving frozen history.
5. **Qualified human network and source rights:** independent professional enrolment, authority, competence, conflicts, expiry, revocation and recipient witness. Academy learners may reproduce public experiments but cannot approve bank collateral or sign a regulator certificate.
6. **Commercial evidence service:** free open verification, paid institution-authorised source comparison and correction SLAs with a real accepted delivery and settled fee. Current x402 challenges and downloads do not establish paying customers.
7. **Standards alignment:** FINOS CDM tokenised asset/settlement models, IETF SCITT and W3C Trust KR reference mappings with specific revisions and accepted external review; no endorsement until confirmed.
8. **Provider independence and resilience:** Cloudflare publishes, authenticates users and stores versioned R2 data; OpenShift runs bounded/GitOps model/evidence jobs; a truly independent third-party runs its own receiver; claims survive either infrastructure failure, and fail visibly when source age or independent proof degrades.

## 80/20 closure order and acceptance gates
| Priority | Owner work required for a true finish | Evidence-based go/no-go |
| --- | --- | --- |
| P0 | Restore qualified signed public root through existing signing/publishing owners, without inventing feed events | Existing source-aware publish-freshness live check has **0** breaches; independent root/witness validation of new bytes |
| P0 | Repair per-adapter NOT_UPDATED source production and preserve actual method/source dates; do not merely re-index old capsules | New independently reproducible input and a correctly versioned capsule; source gaps explicitly HOLD |
| P0 | Ensure H.I.M. queue cannot suppress an unverified human task and change-review is deduplicated | Owner-approved PRs #5211 and #5261 pass protected tests; actual signed human effect still separately proven |
| P1 | Improve actual 34-axis model-evaluation coverage and statistical reliability; use real held-out tasks, independent referees | Actual task denominator, uncertainty, contamination checks and externally reproducible decisions rather than n=24 |
| P1 | Standardise publication-to-independent-receiver receipts across OpenShift and Cloudflare, with no authority conflation | Exactly matching source/method/container version pins, signed receipt only with authorised real signer |
| P1 | Establish secure institutional scope: Cloudflare Access, strong login, Turnstile/WAF/rate controls, privacy and retention, Red Hat workload tenancy | Owner reviews actual live config and verifies a safe submit → review → effect → correction workflow |
| P1 | Win one independent external receiver and one paid institutional evidence case | Written source rights and scope; outside replay, actual time saved, accepted deliverable and payment |
| P2 | Submit source-bound test vectors to FINOS, IETF, W3C under their review/IPR rules | Externally accepted change or independent critique, no assumed group or regulator endorsement |

## Operational treatment
Use the existing 30-minute publishing freshness guard; **do not create another recurring scheduled watcher**. This cross-venue receiver is manual, read-only, and requires no secrets. The generated OpenShift Job manifest is a reproducible sample only. Both provider logs and the aggregate report explicitly say Job success is not publisher acceptance. Cloudflare Workers Queues and Workflows can operate later only with idempotent event keys, credential isolation, actually adopted H.I.M. gates and approved production release. Red Hat's OpenShift AI EvalHub/TrustyAI are supported by the vendor but **were not verified installed** in this dev namespace.

**No production release, website edit, root signing, payment, financial transfer, institutional human approval or external contact occurred in this research.**

References: Council's original scripts/publish-freshness.mjs and DEPLOY-LOCK.md; the six fixed public URLs; Cloudflare Workers best practices https://developers.cloudflare.com/workers/best-practices/ and R2/Workflows documentation; Red Hat OpenShift AI GitOps https://developers.redhat.com/articles/2026/08/26/automating-red-hat-openshift-ai-installations-with-helm-and-gitops .

## Additional decisive finding: newer signed HF capsule index is NOT the served Cloudflare index

The Council's public [HF evidence-index archive for 4 Dec 2026](https://huggingface.co/datasets/csoai/evidence-index/tree/main/measurement-index/2026-12-04) contains 47,252 index bytes and a 4,122-byte signed-run record. Raw index SHA-256 is 6e70e0d1157f77ac6b1ef300e73dbcf3a3886481810024aa8deae51c543afa7e, as_of 2026-12-04T16:52:04Z, chain sequence 40, index root 3f94ac9e0910f4922d565ca36daf8e5938b2e94bd3aca6413bd5ebc25c702ca1 and 10,629 capsules in 12 batches.

**We independently verified Ed25519:** the signed payload's canonical byte hash matches signature.payload_sha256 c883ad6802ea7829908b4a0a60e5714f0535eebf9552feec5af912de9ad1be13; the downloaded actual index hash matches the signed payload's artifact SHA; the Ed25519 signature verifies under the HTTPS-published did:web:csoai.org#board-attestation-1 public assertion key; a one-number payload mutation fails. The exact 3 Dec index SHA-256 8d4ee068490d774d24898d90cab5daa7bbd5de6a01e78b472155a1c6bf596827 matches 4 Dec prev_index_sha256, and chain 39→40/dates match. This is an **authenticated publisher signature and immediate predecessor linkage**, not an independent signed original GSPC measurement, Bitcoin timestamp verification, issuer/finance truth or external SCITT Transparency Service registration.

**Two separate release gaps remain:** the Cloudflare-served index at the recorded 5 Dec 02:14 local and OpenShift readback was still dated **30 Nov**, source SHA 01791b4dacae92aac3ecb7cea74317156810b7a6bcd68dedfdb5a872d5e8af53, rather than the independently verified 4 Dec signed HF bytes. The signed 4 Dec upstream file also has **10 NOT_UPDATED source adapters**, so promoting its signed index would improve mirrored publication freshness but NOT restore live measurements from those adapters. Neither index is the separate older 452-card public /root.json; its 72-hour freshness repair has an independent signer and original root/tree-witness gate.

**Reusable method:** verify-hf-capsule-index.mjs and its nine negative-control tests, using saved publisher-owned 3/4 Dec JSON files and a minimal public-key-only DID snapshot. The tests verify exact raw artifact SHA, Ed25519, DID assertion membership, source-chain step, predecessor digest, ten pending adapters, tamper rejection and recorded Pages mirror difference. No private key, institution credential or OTS confirmation is present. New unit total **29/29 local research tests** before protected CI. Public owner handoffs were added to the existing daily capsule index [PR #5282](https://github.com/CSOAI-ORG/councilof-ai/pull/5282) and the [root publisher issue #4056](https://github.com/CSOAI-ORG/councilof-ai/issues/4056); no duplicate scheduler or uncontrolled Pages write was created.

## 10 December 2026 — fixed-scope, customer-first acceptance readback (additive)

The same existing cross-venue research workstream now includes `buyer-journey-readback.mjs`, its **20 synthetic/negative controls**, and one **dated, unsigned public-route observation** in `buyer-journey-live-2026-12-10.json`. This is not a second publishing service or a new scheduler. The existing research QA workflow runs `*.test.mjs` and therefore covers this new suite as part of the same protected PR.

**Actually executed on a Council-owned computer at 00:38 UTC, 10 December:** fixed, bounded unauthenticated GET requests, redirects deliberately not followed, and no payment tokens, emails, form submissions or privileged actions. The permitted observations are route status codes, selected schema/count/date fields and body-byte SHA-256s; the captured report contains **no page bodies, payment terms, private keys or personal information**. The dynamically selected one-leaf proof lookup uses a syntactically verified hex digest but is reported as **SELF-REPORTED PARITY ONLY**, not a fresh independent signature verification.

**Measured customer journey:**
- Homepage, products, pilot, membership, contact, public verifier, GSPC, capsule index and public H.I.M. state all answered HTTP 200. GSPC declares **34 axes**, which does not establish current model tests or independent trust.
- `/catalogue` answered **404**; this breaks older Hugging Face dataset-card journeys. Existing draft [#5393](https://github.com/CSOAI-ORG/councilof-ai/pull/5393) proposes a 308 redirect.
- Membership HTTP 200 still contains an **unapproved recurring 30-claim capacity promise**. Existing draft [#5416](https://github.com/CSOAI-ORG/councilof-ai/pull/5416) proposes to remove that claim; no approved contract or reviewer capacity was proven by this test.
- Free previews for Article 50, Article 53, DORA and CRA returned **HTTP 200**. Their newest relevant signed cards were **37.46 days** old. Relevant counts **19/269/269/67**; non-Article-50 previews explicitly disclose truncated summary card lists, rather than misrepresenting the subset as the complete corpus.
- The unpaid Article 50 `bundle=1` read returned the expected **HTTP 402 x402 v2 challenge with one advertised option**. No wallet use, payment, settlement, paid output or independent receiver acceptance occurred.
- The public H.I.M. endpoint returned a status document, **not** evidence of a qualified human decision. The public root was HTTP 200 but outside its 72-hour freshness threshold; capsule-index recency did not establish source-adapter freshness.
- `HOLD_BUYER_ACCEPTANCE_PRECONDITIONS`: **seven** blockers, consisting of the catalogue redirect, unapproved membership wording, stale root and four outdated obligation evidence previews.

**Acceptance sequence:** qualified source observations and legal applicability → protected signed-root release → source-aware live freshness → deploy/mirror parity → corrected catalogue and capacity copy after human review → independently authenticated free proof → controlled paid request and settlement → delivered artifact digest and independently observed recipient effect → dispute/correction process → explicit customer acceptance. The first eight public GET-related steps are *not* an accomplished end-to-end paid institutional customer.

**Reproduce:** `node --test research/cross-venue-public-proof-2026-12-05/buyer-journey-readback.test.mjs` (offline) and `CSOAI_RUN_BUYER_JOURNEY=1 node research/cross-venue-public-proof-2026-12-05/buyer-journey-readback.mjs` (bounded live public readback). Do not turn this into an unsupervised scheduled buyer or settlement service. Exact 10 December report remains a historical observation; do not present it as continuously live.
