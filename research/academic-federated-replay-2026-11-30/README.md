# Federated GSPC research-quest interoperability pilot

**CSOAI / Council of AI · research-only · 30 November 2026**

A small **source-replay / human-review handoff** that adapts existing Academy, GSPC, 33-capsule and Claim Maintenance tooling. It is NOT a second GSPC engine, canonical capsule emitter, Council attestation, live MEOK service, enrolled human, accredited training course or legal/compliance decision.

## Executed, not imagined

- M2 macOS arm64: **22/22 unittest cases passed**. All source mutation/authority/conflict controls are authored synthetic fixtures.
- Public historic 33-capsule batch record: 3338 bytes at https://councilof.ai/measurement-capsules/v0.2/a2a_card/record.json; SHA-256 **180a16f838f33372e1e6345fb272d7b3427a55dacee5571c34a6947a116cc6b6**, result **REPRODUCED_SOURCE_ONLY**.
- Official UK Data Protection Act 2018 section 1 XML: 22953 bytes at https://www.legislation.gov.uk/ukpga/2018/12/section/1/data.xml; SHA-256 **13c47824d9865f2beaa12e01e343834bfd399636cb1d7e06c7bbd0c5801e9159**, result **HOLD_QUALIFIED_LEGAL_REVIEW**. Exact published legal text bytes do not establish in-force status, legal applicability, human decision or compliance.
- These two actual HTTPS readbacks occurred at **06:03 UTC on 30 November**. See real-source-readbacks.json. Subsequent changes need a new source revision, never an overwritten historic receipt.
- Both academic returns are **unsigned**, lack independent outside recipient acceptance and grant no execution authority. These examples do not re-verify the full signed 33-capsule Merkle/Ed25519 archive: use the Council's existing capsule verifier for that.

## Run locally (Python 3.9+ stdlib; no API keys)

1. python3 -m unittest -v test_quest_receiver
2. python3 quest_receiver.py a2a-33-batch.task.json --out /tmp/my-a2a-quest-return.json
3. python3 quest_receiver.py uk-legislation-source.task.json --out /tmp/my-uk-source-return.json

The runner fetches only two allowlisted public HTTPS hosts, limits responses to 2 MB, and never writes to either. Changed/unavailable sources return HOLD rather than changing an old digest. The UK legal source is expected to remain HOLD pending a genuinely qualified legal determination. Neither replay is an official GSPC measurement.

## Why this helps scale qualified humans

**Research Commons:** A lecturer, research software engineer or voluntary contributor can copy a task and return a reproducible source digest with its environment and first discrepancy. Ordinary GitHub PR/issue review supplies an open participation channel; a mentor still reviews the work.

**Academy:** A lab can award a completion record tied to an independently reproduced task and a stated assessment rubric, not professional accreditation.

**H.I.M. / MEOK:** When the task concerns legal interpretation, a live token, custody, settlement, sensitive claims or an actual agent effect, the task returns HOLD. A separately authorised institution supplies the real human identity, competence basis, scope, expiry, conflict check, decision, and independent observation of any effect. A self-stated reviewer name or badge does NOT count.

**GSPC / Harness X / Layer O / Reaction / Claim Maintenance:** Use the existing applicable axis, task/method/source pins, correction candidates, relevant regulatory edition and source-change dependencies. Do not run unrelated axes or declare universal compliance.

**Digital twin / RWA / COBOL / SovX:** The same evidence thread can refer to an asset or legacy event, but an official register, accurate token/issuer ID, legal entitlement, cash leg and real approval are not established by a source hash.

**Plugin / MCP / membership / x402:** This is a free reproducibility example that a working group can use. Paid service tiers may offer recurring evidence rechecks and funded mentoring. A payment challenge, accepted payment, delivered digest, and customer acceptance are different events.

## Real programme routes (NOT affiliations)

- Turing external collaboration: https://www.turing.ac.uk/partnering-turing ; The Turing Way: https://github.com/the-turing-way/the-turing-way ; open teaching: https://github.com/alan-turing-institute/skills
- OpenID Agent Auth (AAuth): https://openid.net/wg/aauth/ (standards participation requires IPR contribution agreement).
- OpenSSF ORBIT, AI/ML security, global cyber policy: https://openssf.org/community/openssf-working-groups/
- FINOS CDM Tokenized Assets, Collateral and Tech Architecture: https://cdm.finos.org/ (EasyCLA and WG review for model changes).
- MLCommons AI Risk/Reliability: https://mlcommons.org/working-groups/ai-risk-reliability/ai-risk-reliability/
- AAIF Identity & Trust, Observability, Regulation and Agentic Commerce: https://aaif.io/working-groups
- LFX Mentor and Program Admin: https://mentorship.linuxfoundation.org/programs/enroll (programme approval, funded mentor effort and eligibility, no automatic access).
- NSF NAIRR research portal: https://www.nsf.gov/focus-areas/si/nairr (U.S. eligibility and resource allocation review).
- GitHub Classroom was retired on **28 August 2026**; use ordinary GitHub repositories, Actions or eligible education partner solutions. https://docs.github.com/en/education/quickstart

## Human, legal and commercial acceptance

- No university, foundation or academic affiliation is claimed or implied.
- Publication of a student's output requires explicit consent, privacy terms, licensing clarity, accessibility and, where applicable, institutional ethics and safeguarding review.
- Avoid replacing paid skilled work with unsupervised unpaid labour. Sponsor-funded fellowships or stipends may be appropriate; payment amounts, timing and tax/employment terms must be separately agreed.
- Separate learner / technical contributor / vetted specialist / institution-authorised actor. Courses and badges never automatically confer a legal mandate.
- Real outside acceptance requires named external recipient, exact task revision, exact byte/metric match or reproducible discrepancy, dated return, and permitted publication scope.
- A proposed **£10,000/year** enterprise membership is a market hypothesis. A paid pilot requires written scope, independence policy, verified deliverable, accepted receipt and matched payment. Sponsorship cannot buy favourable ratings.
- Measures: contributor starts/completions, independent reproductions, true corrections, reviewer minutes, false HOLD rate, useful reusable fixtures, number of institutional conversations, quoted/accepted scopes, settled payments and renewals.

## Existing software to reuse rather than duplicate

https://councilof.ai/academy/ · https://councilof.ai/dashboard/?tab=research · https://councilof.ai/gspc-verify · https://councilof.ai/measurement-capsules/v0.2/ · https://councilof.ai/pilots/agent-authority/membership/

Existing internal roadmap: https://chatgpt.com/space/page_9266009574fc8191b85e7c4fa582ecbd

**Research draft only. No automatic signing, public GSPC-grade promotion, privileged action, institution enrolment, new live backend or release bypass.**


## Additional actual point-in-time law experiment (30 November, 06:10 UTC)

The strict receiver remains source/authority-only. A separate experimental compare tool distinguishes original XML-byte drift from scoped provision-text drift; both changed-source cases require **qualified review**.

Run the two official source snapshots:

    python3 official_edition_compare.py \
      https://www.legislation.gov.uk/ukpga/2025/18/section/1/2025-12-01/data.xml \
      https://www.legislation.gov.uk/ukpga/2025/18/section/1/2026-11-09/data.xml \
      --out /tmp/uk-section1-compare.json

The 2025-12-01 XML was 16,301 bytes, raw SHA-256 570487593882b3f8e3f179be9668d1840e565891b6a6fb143f64099d41e61919; the 2026-11-09 XML was 16,243 bytes, raw SHA-256 2e29d317734a8d9dd9fecb6c07d34af62a451d2f4fdb01ae80ede1bf2b0d1593. The experiment extracted exactly one P1group and collapsed whitespace in its text. Both versions produced the *same selected-provision-text digest* 6188132522aca709bbaafb04e0a5481832dae0928bf1f2913f8b7db179c1e1a2. Output BYTE_DIFF_TEXT_EQUAL_REVIEW, exit code **2 by design** so CI cannot silently treat a changed publication as cleared.

This result means the selected extractor saw a matching text body after removing whitespace differences, **not** that all legal annotations, operative dates, other articles or legal materiality were identical. No legal interpretation or regulatory compliance decision was made. The two point-in-time official reads and the exact paired output are in the adjacent JSON files.

All 13 new comparator tests plus the earlier 22 tests passed on **both** connected Macs (35/35 each; first-party cross-device, not an external lab). The original first failure—empty normative text was incorrectly accepted because the heading existed—was detected by an authored negative control, corrected, and both 35-test suites rerun green. This corrected implementation is the committed source on the draft branch.

**Next**: owner review, additional official versions with a qualified law-specific normaliser, one legal expert checking applicability, and a true outside recipient returning a reproducible digest. Reuse Council's existing frozen charter corpus and regulatory-at-measurement method; do not promote this standalone study into the signed GSPC board.
