# RWA continuous evidence → FINOS CDM 7 → H.I.M. candidate boundary
**2 December 2026 · Council of AI · DRAFT research, not production, standards conformance, financial or legal advice**

## New runnable technical handoff

RWA research PR #5201 now includes `rwa_exception_handoff.py` and independent `rwa_exception_receiver.mjs`. They consume the already proven ORIGINAL Council Evidence Fabric three-event graph, the ORIGINAL Venturi v0.2 three-capsule RFC6962 research root, RLUSD published user terms, the Oct 30 issuer-hosted reserve report, two real same-index XRPL operator reads, and the four source-status regulatory observations. The builder **recomputes canonical event IDs and capsule/root hashes** from source-owned code instead of accepting caller-reported SHA strings.

Two read-only modes deliberately have different outcomes. `PUBLIC_RESEARCH_ONLY` is **two routine monitored observations (ledger advance and unchanged issuer terms), two technical source-normaliser review candidates (NYDFS 2022 webpage and future UK FCA webpage byte drift), one source-recovery candidate (unavailable proposed NYDFS Part 202 PDF), and two future-effective rule watches without current legal authority**. It creates **zero institution-appropriate H.I.M. human cases**. `PLEDGE_REVIEW_SIMULATION` additionally creates two **unassigned prospective** cases: (1) authorised multi-network supply versus single-XRPL metadata/dated reserve reconciliation and (2) trustee/customer entitlement as of the older financial report. It still creates **zero actual H.I.M. cases, zero signed decisions, zero asset transfers and zero corrections**.

All case IDs are deterministic SHA-256-derived identifiers binding the subject, typed issue and real source digest (or an explicit SOURCE_UNAVAILABLE marker). An unavailable document has a null **source-bytes SHA**, not a made-up hash of its document name. Subsequent replays produce the same IDs, so unchanged evidence cannot inflate a human queue. All cases explicitly state `assigned_reviewer_identity:null`, `authenticated_institutional_mandate:false` and `real_HIM_case_created:false`. Financial/legal reviewers can only be enrolled through a later institution-approved identity/mandate/effect process; current H.I.M. MCP does not allow an RWA framework or an agent-created human decision.

## Core H.I.M. trust finding and separate fix

The existing read-only H.I.M. MCP research adapter could hide a task when its local pack listed a fabricated `human_decisions` row for that task, **without verifying a human signature**. This was reproduced in an isolated test. The agent-side `him_attest_decide` already refuses direct approval, so this was a **misleading completion signal**, not a demonstrated settlement-authorisation bypass. Dedicated [draft PR #5211](https://github.com/CSOAI-ORG/councilof-ai/pull/5211) changes the queue to retain tasks as unverified until an actually enrolled, authenticated, authorised person can be checked. It preserves array response format, validates task shape and passes 10 owned-machine tests. Real institutional authority remains not installed.

## FINOS CDM 7.0.0 source-verified mapping

Using immutable FINOS/common-domain-model repository revision `217bc3f5bbd8e7f6c889c442e9685c51cb32d83b`, we verified four original sources, including model definitions, event state, Tokenized Assets WG scope and 2026 roadmap. Official FINOS documentation describes CDM 7.0.0, including Asset and Settlement types and finance lifecycle modelling. Its Rosetta `choice Asset` lists Cash, Commodity, DigitalAsset and Instrument, with **DigitalAsset explicitly excluding digital representations of other assets**. The WG **intends** additional token protocol and blockchain representation fields and a roadmap lists TokenisedAsset/DTI/lifecycle work. Do NOT assume the future type has already been ratified or that any RLUSD/RWA study is a valid CDM 7 object.

`rwa_finos_cdm7_fieldmap.py` produces a source-pinned *external evidence-sidecar fieldmap*, not a Rosetta/CDM-validated object. It links the three Council source event IDs and three research capsule IDs, keeps issuer and collateral trustee as separately publisher-described parties, and leaves trade state, business event, underlying instrument/right, transfer-agent control register, token DTI, cash settlement, customer entitlement and future financial effects explicitly **UNKNOWN/UNVERIFIED**. It cannot be used as an investment recommendation, token issuance record, underlying legal instrument or FINOS endorsement.

Sources:
- FINOS current working group: https://cdm.finos.org/docs/cdm-tokenized-assets-wg/
- FINOS 7.0.0 working groups: https://cdm.finos.org/docs/working-groups/
- Pinned source `Asset`: https://github.com/finos/common-domain-model/blob/217bc3f5bbd8e7f6c889c442e9685c51cb32d83b/rosetta-source/src/main/rosetta/base-staticdata-asset-common-type.rosetta
- Pinned source `TradeState`: https://github.com/finos/common-domain-model/blob/217bc3f5bbd8e7f6c889c442e9685c51cb32d83b/rosetta-source/src/main/rosetta/event-common-type.rosetta
- WG roadmap: https://github.com/finos/common-domain-model/blob/217bc3f5bbd8e7f6c889c442e9685c51cb32d83b/ROADMAP26.md

## IETF SCITT and publication-status boundaries

- **RFC 9943** is the SCITT architecture. **RFC 9942** defines COSE receipts. Neither certifies an underlying asset's legal title or a signer’s professional competence.
- In late November 2026 IETF SCITT WG also had a Merkle Mountain Range receipt profile draft and a CCF receipt profile under IESG evaluation, while SCITT Reference APIs had reached the RFC Editor's queue. Those statuses must be verified on exact dated IETF Datatracker observations and **must not be called fully published RFCs** before publication.
- The Council's `draft-templeman-scitt-measurement-capsule-01` remains an individual Internet-Draft, **not** an adopted working-group RFC. A registered SCITT Signed Statement and actual TS receipt require a real transparency service; the Council research graph/plain JCS hash and unsigned RFC6962 root are not one.

## Execution and release acceptance

Locally, the incremental RWA review/receiver/FINOS test additions consist of **31 Python + 24 Node** case-routing controls plus **19 Python** FINOS model/source checks, added to the earlier 245 Python + 111 Node. New RWA count: **295 Python plus 135 Node = 430 scoped controls per Council-owned Mac** after both-machine readback. The independent public issuer/finance source facts remain dated; no institutional owner, enrolled human, transfer or sale results from internal tests.

Run from the research folder (no third-party packages beyond the original Council crypto libraries already used by Venturi):

    python3 -m unittest discover -p 'test_*.py'
    node --test *.test.mjs
    python3 rwa_exception_handoff.py --out /tmp/rwa-source-cases.json
    python3 rwa_exception_handoff.py --mode PLEDGE_REVIEW_SIMULATION --out /tmp/rwa-pledge-review-simulation.json
    node rwa_exception_receiver.mjs --pack /tmp/rwa-pledge-review-simulation.json --thread rwa-rlusd-evidence-thread.json --capsules rwa-venturi-capsule-research.json
    python3 rwa_finos_cdm7_fieldmap.py --out /tmp/cdm7-sidecar.json

Network source recheck (opt-in): `python3 rwa_finos_cdm7_fieldmap.py --out /tmp/cdm7-source-check.json --live-source-check`. It fetches four fixed public FINOS sources at an immutable commit and refuses a changed hash. No unknown remote URL, private bank source or payment is accepted.

**Next real go/no-go, not automatable from this research:** (a) Council scientific owner freezes an independent method and submits approved capsule to actual official GSPC only after its own acceptance, (b) issuer/transfer-agent/collateral trustee permits legally controlling contract/register/cash records, (c) independent counsel assigns actual jurisdiction/effective rights, (d) institution provides verified identity, competence, mandate and revocation with human signature, (e) a receiving bank/insurer independently verifies the same event on its own infrastructure, (f) a real paid service is delivered, accepted and settled, separate from an advertised x402 402 challenge. Root signing/SCITT registration after authority and method gates, not in place of them.

**No new scheduler, separate RWA backend, automatic external outreach, sign key, real H.I.M. case or production merge was created.** Existing Global Regulatory Watch, correction queue, Academy, Council OS, Reaction Engine and product launch owners remain the implementation lanes.
