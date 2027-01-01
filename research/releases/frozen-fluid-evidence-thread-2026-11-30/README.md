# Frozen-to-fluid evidence continuity — source-pinned technical study

30 November 2026 · CSOAI research draft · **NOT a new official GSPC grade, signing ceremony, deployed digital twin, tokenised asset, certified compliance decision or real BFT quorum.**

This branch records multiple **actually executed** studies in Hugging Face CPU compute. Under the owner's 1 December 2026 freeze on external compute, none of these studies is to be re-run on Hugging Face or any other platform; only local replays are allowed. It does not modify Council's canonical signed evidence, public roots, benchmark scores, 34-axis roster or regulatory mappings. Outcomes include failures. The research package was assembled for Hugging Face, but the available credentials returned HTTP 403 for both direct upload and PR creation, so public Hub publication is **not claimed**.

## Results

| Lane | Observed | Boundary |
| --- | --- | --- |
| 33 capsules / 33 roles / 34 axes | Recomputed original 33 A2A capsule root and state counts (13 VERIFIED, 12 UNCHECKABLE, 8 FAILED). Identified historical 33-axis fluid map missing the current 34th, `watchdog-ingest`. Historical 33-seat BFT structure has **0 authenticated votes**. | 16 authored deterministic source-routing tests included 13 adverse conditions. These are negative-control fixtures, **not** real-world safety outcome data. |
| Signed records and ceremonies | Independently recomputed live 452-card public root and verified Ed25519 using currently served DID JWK; verified 97-entry corrections ledger content ID and separate signature; verified signed historical 33-capsule batch. Mutations to signed fields rejected. | The 452-card root had `as_of=2026-11-21T23:11:50Z`; not a 30 Nov root. A Bitcoin witness sidecar reports confirmation, but an attempted `ots verify` could not independently check it due absent Bitcoin RPC credentials/node. These are distinct signed subjects, **not one combined proof**. |
| GSPC referee | Ran existing deterministic referee on public GSPC board: 34 axes, 14 model comparison, 0 separated leaders, 7 TIE, 7 UNTESTED. False claim of one separated leader received DISSENT; duplicate axis CANNOT_REPRODUCE. | Validates source-bound aggregate rules, not publisher authenticity, model quality, independent human authority or live BFT. |
| Actual 67-item CPU model trial | On published GSPC conformance (35) and openness (32) banks, pinned SmolLM2-135M-Instruct received matched plain and GSPC-method-guided prompts; deterministic Council parser scored outputs. Plain 4/67 correct (13 parsed), guided 0/67 (0 parsed); exact paired McNemar p=0.125. | **No evidence of uplift**. Tiny model poor at requested label output. Banks are public, not unseen. Not equivalent to running full integrated GSPC + MEOK + referee. A no-model majority-label baseline on the same 67 items scores 34/67 (Wilson 95% 0.39–0.62), so both arms are far below a trivial baseline (recomputed from the raw pairs, 2 Dec 2026). |
| Digital twin evidence | Fetched real public Aviva issuer announcement (XRPL sterling fund/digital-twin description) and separately Council historical BUIDL cross-ledger record. Produced two **distinct-source** research capsules and research-key-signed RFC6962 batch. Tampered source/authority/asset identity rejected; both public-source and simulated transaction outcomes held. | No live Aviva, BUIDL, issuer, transfer agent, legal ownership, cash settlement, token creation, or authorised financial action. Research-only temporary Ed25519 key has no Council DID authority or OTS inclusion. |
| Regulatory source readiness | Six official discovery/document surfaces checked: UK provision+changes, US Federal Register, Canada, Australia readable; EUR-Lex AI Act ELI returned HTTP 202 and stayed UNQUALIFIED. | Endpoint retrieval does not establish article text completeness, legal status as of an earlier date, applicability or certified compliance. |

## Principal engineering thesis — the common denominator

The reusable mechanism is **evidence continuity across state change**:
1. Identify the actual subject, source authority, jurisdiction, revision, effective date, rights and source hash.
2. Choose **only applicable** GSPC axes and pin measurement methods, evidence scope and negative controls.
3. Produce a content-addressed measurement capsule and independently replayable proof with its precise limits.
4. A separate referee checks reproducibility, claim boundaries and missing data, not a majority vote over truth.
5. When a source, state, mandate or risk changes, propagate a *candidate* correction through the dependency graph, preserve prior records and keep unknowns HOLD.
6. Route consequential decisions through a verified human principal and a legally/operationally scoped permission, then independently witness the executed effect and bind a new receipt.

This could be reused for AI agents, digital twins, tokenised assets, COBOL-to-digital bridging, insurance, governance and regulatory evidence, **without** giving CSOAI custody, regulatory authority or legal title. A digital twin additionally needs a real state model, trustworthy event source, synchronisation and owner-defined transitions. Cryptographic integrity is not a substitute.

## Operational gaps

- Public HITL reports 34 GSPC-derived modules and an operator-token/decision-store path, but explicitly does **not** verify operator identity, human presence, professional competence or execution authority.
- The 33-role council remains a role registry, not independently administered 23-of-33 BFT.
- Real financial register-to-ledger reconciliation and trusted cross-organisation effect receipts are unmeasured.
- A genuine historic `as_of` legal provision check needs official text versions, effective/commencement dates and explicit jurisdictional applicability, with human legal review where needed.
- The separately signed root, capsule batch and correction ledger still lack a tested cross-object inclusion/dependency receipt accepted by an outside receiver.
- No accepted paid institutional membership or independent external adoption follows from repository or Hub download counts.

## Product surface, not a new monolith

- **GSPC:** measurement, method, typed applicability and referee.
- **Venturi / Layer 0:** content-addressed observations, Merkle/Ed25519 root verification, timestamp witnesses.
- **Reaction + Claim Maintenance:** version history, dependency invalidation, correction and withdrawal.
- **MEOK / H.I.M. / Academy:** explanations, routed challenges and genuine bounded human decision when authority is established.
- **SovX / digital twins / COBOL / RWA:** optional domain adapters; no issuer/custodian inference.
- **Plugin / MCP / API / RAS / x402:** multiple delivery surfaces over the same evidence contract; free public verification, paid *service* scope separated from outcomes.

## Reproduce

The JSON results retain source revisions and hashes. See `replay/*.py` for the executed (and partially network-dependent) methods. Dependencies are Python 3.12; root/twin signature checks use `cryptography`; paired model calls used compatible CPU `torch`, `transformers` and `huggingface_hub`. Replay against a live source may produce a new digest and MUST report it rather than disguise it as the old snapshot. Raw 67-item response output remains in the HF sandbox pending publication authorization; summary and exact protocol are retained here.

This research is presented for independent review and protected CI; no automatic promotion to Council's signed measurement registry.
