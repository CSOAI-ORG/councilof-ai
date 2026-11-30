# Academic Federation: endpoint and release operating runbook
**Council of AI · 30 November 2026 · release candidate in draft PR #5154**

## Release scope
This is a public, bounded, *research-only* source-integrity exercise, not a second GSPC engine, a user-enrolment system, a signed Council measurement, an academic affiliation, legal advice, a functioning human approver, a bank/token service or a subscription sale. A release must pass the normal protected deployment process. No existing historical capsule, correction or root is rewritten.

## Existing infrastructure reused
| System | Existing owner/surface | Added integration | Boundary |
| --- | --- | --- | --- |
| GSPC | /api/gspc and existing 34 measurement axes | Task names applicable axis and pinned source | Not all-axis compliance or model uplift |
| Historic capsules | Signed A2A archive, verifier | Public 33-capsule batch record hash example | No new signature or 33 authenticated council votes |
| Council OS / Harness X / Layer O | Role, source and authority contracts | Explicit subject/method/rights/authority flags | No delegated execution rights |
| Claim Maintenance / Reaction | Public correction lineage and watch | Mismatched source → HOLD and candidate review | No automatic material change conclusion |
| Regulatory | /api/regulation and global regulator watch | Public bounded feed as-of visibility and UK legal HOLD | Not all jurisdictions or article-level applicability |
| Academy / lab | /academy, Experiment Studio, research-commons, learning-scenarios | Reproducible GitHub quest and no-login front door | No new LMS, private student grading or accredited course |
| MEOK H.I.M. | /api/hitl plus existing receipt prototypes | Human gate visibly separated from self-reported hash | No identity, real human, action or professional authority created |
| Service and membership | Existing membership page, RAS and x402 | Sponsor/reviewer paths link to existing offers | No payment, settlement, quote acceptance or service delivery |

## Exact new URLs to verify after protected deployment
1. GET /research/academic-federation/ — accessible HTML, public GitHub fallback, four participant roles, consent/terms warning, existing service links.
2. GET /api/academic-federation — schema csoai.academic-federation/0.1; exactly two historic source pins; no personal data or stateful enrolment.
3. HEAD /api/academic-federation — HTTP 200, empty response, no side effects.
4. POST /api/academic-federation — bounded 2,048-byte JSON body with task ID/digest, source digest, self-reported provenance, two false authority/certification flags. Never stores user data, fetches external URLs, grants authority, creates a live capsule or performs payment. States: REPORTED_HASH_MATCH_NOT_ATTESTED; HOLD_QUALIFIED_LEGAL_REVIEW; HOLD_REPORTED_SOURCE_CHANGE; or explicit rejection. Same-origin POST; no cookie/session.
5. Existing paths /api/gspc, /api/learning-scenarios, /api/research-commons, /api/regulation and /api/hitl remain managed by current owners. No conflicting replacement endpoints.
6. Outside participation routes to GitHub issue #5155; code and machine outputs remain in draft PR #5154. Participant terms are a draft, not a binding live sign-up contract.

## Evidence checkpoints
- Old A2A batch record, 3,338 bytes at 30 Nov 06:03 UTC; SHA-256 180a16f838f33372e1e6345fb272d7b3427a55dacee5571c34a6947a116cc6b6. An independently checked source digest is not a new Council signature or Merkle root.
- Official UK DPA 2018 section 1 XML, 22,953 bytes; SHA-256 13c47824d9865f2beaa12e01e343834bfd399636cb1d7e06c7bbd0c5801e9159. Even a perfect byte match remains HOLD pending an actual qualified legal-applicability review.
- A different official UK Data (Use and Access) Act 2025 section 1 experiment found changed source XML digests but equal selected normalised P1group text. The result is BYTE_DIFF_TEXT_EQUAL_REVIEW, never an assumption that amendments, annotations, dates or legal meaning stayed unchanged.
- Later source differences create a *new* observation and correction candidate under existing Claim Maintenance. No silent history edits or automatic re-signing.
- Distinct cryptographic subjects need explicit inclusion/relationship receipts before combining their trust claims. Existing root signing custody is not proven to be physically separated 2-of-3.

## Human and legal gates before actual outside work
- Learner: adult or institution-authorised supervised participant; rights-cleared task, code of conduct, accessibility, safeguarding where relevant.
- Academic research: university ethics, participant consent, citation/licence/IPR agreements, attribution opt-in and deletion/retention rules for collected data.
- Reviewer: real identity, validated competence, conflict disclosures and permission to access exact material; mere badge, handle or 33-seat title is inadequate.
- Institution-authorised actor: real legal/operational mandate, exact scope, expiry, revocation, consent and independent witness of executed effect.
- Global regulation: correct jurisdiction, official provision and amendment editions, commencement/transitional dates, applicability to subject/activity, rights and qualified legal review. Live endpoint reachability alone is insufficient.
- Digital asset: legal register, beneficial entitlement, issuer identity, chain ID, reconciliation, banking/cash leg, and institutional authority; a hash or experimental digital twin does not prove ownership or settlement.
- Privacy: do not accept student/worker PII, credentials or protected documents through public hashes or GitHub issues. Existing website privacy notice still applies. Human intake must wait for independently reviewed data-protection arrangements.

## Tests and operating probes
Before merge and deploy:
- Python: python3 -m unittest discover -s research/academic-federated-replay-2026-11-30 -p test_*.py -v
- API: npx vitest run functions/api/academic-federation.test.ts
- Front end and monitoring: node --test scripts/academic-federation/*.node-test.mjs
- Normal existing root build/security/Cloudflare protected CI is mandatory in addition to scoped tests.

After approved deployment:
- node scripts/academic-federation/health.mjs --base=https://councilof.ai
- Expected: READ_ONLY_SURFACES_RESPONDING, correct GET/HEAD/POST, no authority flags, and a separately reported regulation feed verification date.
- Any missing endpoint, changed frozen source pin, wrong HTTP state, fabricated approval, or malformed public page is RELEASE_BLOCKED.
- Normal Council Operations Control should monitor the existing URLs after release. Do NOT create a sixth overlapping daily scheduler. Count API availability and exceptions, not people or institutional adoption.
- The POST body cap and no-storage design limit abuse surface but are not a full WAF/rate limit. Review Cloudflare edge rules and logging/retention before large public recruitment.

Rollback: revert the candidate release through the existing protected deployment/rollback lane; do not alter root records, original signed A2A archives, correction history or independent researcher submissions.

## End-user journeys, business and operational acceptance
| Audience | Entry | Real acceptable evidence | Not inferred |
| --- | --- | --- | --- |
| Volunteer developer | GitHub issue + Python replay | Outside-controlled source/readback digest and environment, optional attribution | Council voter, paid employee or trained professional |
| University lecturer | Academy, existing labs, self-contained quest | Named faculty consent and approved supervised pilot | Turing affiliation or accreditation |
| Research reviewer | Correction and non-voting referee | Exact reproducible challenge, scope, credentials and conflict clearance | Operational authority |
| Institution approver | MEOK H.I.M. (separate) | Institution-issued mandate, scoped signed decision and witnessed effect | Approval from model or crowd |
| Bank / AI company / insurer | Existing institutional membership | Written service scope, independent accepted evidence, actual payment | Global compliance or asset custody |
| Sponsor | Project-scoped agreement | Funding + stipend/mentor budget + open publication policy | Ability to buy a favourable finding |

Commercial test: £10,000 annual membership is a proposed price, not signed revenue. At that fee, 100 institutional members = £1m gross/year, 1,000 = £10m. Costs include specialist time, research ethics/legal oversight, cloud compute, source licences, liability and support. RAS/x402 charges only for defined accepted machine-to-machine deliverables after actual payment and recipient proof.

## Launch owner checklist
- [x] Two owned Macs independently passed 35 archived research + legal-version tests.
- [x] Bounded source catalog and stateless digest checker, frontend, tests and read-only health probe created on a draft branch.
- [ ] Protected CI and deploy preview validated against the exact candidate commit.
- [ ] Legal/security/privacy owner accepts the participant messaging and website route.
- [ ] Council scientific/Academy owners approve method, licence and negative controls.
- [ ] Production merge and deployment with verified live readback and rollback plan.
- [ ] Actual third-party operator returns independent digest/discrepancy and consents to public attribution.
- [ ] University/foundation validates scope and participation, rather than merely being named as a target.
- [ ] Real authorised human and independent effect receipt demonstrated for a permitted workflow.
- [ ] One buyer accepts a paid delivery, separate from quote/invoice/payment request.

Link to live source of action and acceptance: PR #5154, issue #5155 and the existing Council Operations, Regulatory Watch, Academy, MEOK and GSPC product ownership registers.
