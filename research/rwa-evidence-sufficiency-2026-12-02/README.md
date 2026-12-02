# RWA evidence continuity: GSPC, Measurement Capsules, SCITT, FINOS and MEOK
**CSOAI · 2 December 2026 · source-pinned RESEARCH-ONLY profile, not bank integration**

## Why this is a coherent new offer, not a new token or another backend

The Council should supply an independently checkable evidence sufficiency and correction layer *beside* existing tokenisation rails. A digital twin contains a state model, its issuer/controlling register, authorised event source and synchronisation logic. Measurement Capsules are dated independent observations that can **document a twin's evidence thread**, not create legal title, custody, a repo agreement or a transferable asset.

Use the current RWA paid evidence surface GET /api/rwa/evidence, SovX / Venturi, GSPC, Layer O / Harness X, Claim Maintenance, Reaction Engine, MEOK H.I.M., and the existing capsule verifier. This pilot emits only a distinct **unsigned research sidecar**, not a new canonical capsule version, RFC 9942 receipt, customer settlement or GSPC measurement. The free GSPC board, root, verifier and existing public source reads remain public.

## What the real pinned inputs establish

All four actual input JSON objects were fetched read-only from Council Git commit a85ec1b00948a20729d829c662a78632403668e0. The script verifies exact SHA-256 of every source before it interprets anything.

| Pinned source / original date | Observation | Missing authority |
| --- | --- | --- |
| Public BUIDL reader, 25 Sept 2026 | ISSUER_LIST_UNAVAILABLE; 0 per-ledger rows; UNRECONCILED_WITH_TRANSFER_AGENT | No issuer-published deployed contract/ledger ID, transfer agent register, legal rights or settlement read |
| RWA figures, 15 Sept 2026 | 6 heterogeneous historical metrics. 4 OBSERVED, 1 UNMEASURED, 1 STALE | Represented USD and distributed USD are different scopes; old figures are not current prices or transferable collateral |
| COBOL / ISO 20022 evidence, 29 Oct 2026 | Existing 36-case experimental source; sample string amounts 1250000.50 EUR agree | Decimal parity is NOT a bank payment, token transfer or DvP settlement |
| GSPC specialist registry | 34 logical specialist definitions, nine potentially relevant RWA axes | Logical definitions do not create 34 independent human assessors or replace the separate 33 capsule/33 BFT proposal sets |

No actual asset issuer/administrator/custodian gave permission or data for this pilot. No Aviva/BlackRock partnership, CSD settlement, or real financial entitlement is claimed. All source observations are historical and stored as separate time-scoped facts.

## The interoperability baseline for tokenised assets

The shared tuple is asset legal identity + source/issuer + representation type (native/digital twin/wrapped/unknown) + network/issuer/token address + onchain source/height + register authority + trade/business event + cash/settlement evidence + source revision/hash/time + GSPC method/axes + jurisdiction/provision and applicable date + independent measured/unknown state + optional separately signed receipt/correction/decision/effect references.

| Plane | Owner of authoritative fact | Council sidecar | Safe failure |
| --- | --- | --- | --- |
| Product/asset | Issuer, fund and register | Source-pinned issuer declaration, product type/ISIN/class when established | Unknown identity/contract => HOLD |
| Protocol/ledger | Network/consensus/operator | Exact ledger height/hash, balance proof/peer agreement evidence kind | Operator API not legal title |
| Controlling entitlement | Transfer agent, custodian, beneficial register | Exact reconciliation evidence/reference | Absent/conflicted rights => HOLD |
| Monetary settlement | Bank/counterparty and applicable market infrastructure | ISO 20022/CDM event identity, cash leg, atomic units, decimal scale | COBOL parity alone cannot clear DvP |
| Applicable law | Official legal publisher and authorised expert | Jurisdiction, official provision/version/commencement, reviewed applicability | Source digest alone cannot determine law |
| Measurement | GSPC / independent measurer | Declared-versus-observed, source digest, differential, valid method, UNCHECKABLE/HOLD state | No measurement should confer action authority |
| Transparency | Signed statement issuer + real transparency service | Digest of actual statement and RFC 9942 proof after genuine TS registration | No local hash masquerades as SCITT receipt |
| Human decisions | Institution-authenticated permitted principal | Separate mandate, competence, conflict, expiry, signed decision and independent effect | Badge, shared token, BFT role nickname cannot authorise action |
| Corrections | Claim Maintenance and source owner | Explicit version predecessor, later review, impacted claims | Append changes; never silently rewrite signed history |

### Standards and research connection

**RFC 9943** is the SCITT architecture: signed statement issuer, transparency service, relying party and receipt are distinct. **RFC 9942** describes COSE Receipts proving structural statements about verifiable data structures. Registration proves a statement was recorded, not that any asset is real, owned, lawfully transferable or correctly valued.

**draft-templeman-scitt-measurement-capsule-01** was published as an **individual IETF Internet-Draft on 27 October 2026**, NOT a formally adopted RFC. It profiles an independent declaration/observation/differential, including UNCHECKABLE, and leaves decisions and permissions with the actor. An RWA companion should start as a *domain test vector and sidecar fieldmap*, rather than proposing a conflicting new RFC immediately.

**FINOS CDM Tokenized Assets WG** is working on token protocol/standard fields in Asset and Settlement structures. Council's sidecar can reference an exact CDM version and event ID plus financial custody/settlement evidence without assuming CDM WG endorsement or claiming validated CDM conformance. ISO 20022/COBOL amount representation is a valuable adjacent evidence lane, not a counterparty or issuer permission.

IOSCO's November 2025 tokenisation report and IMF/BIS 2026 research emphasise remaining risks in legal rights, settlement, custody and interoperability. These justify measuring cross-system *evidence continuity*, rather than token price or unlicensed ratings.

## Six experiments and the business flywheel

1. **Real historic source pin / BUIDL:** exact-byte GET for four Council source files at a specific commit, source schema check, RWA metric scopes and issuer-deployment unavailability. Result must HOLD.
2. **Cross-category fraud controls:** represented vs distributed mix-up, stale-price use, wrong asset/contract, fabricated SCITT receipt, invented global-regulation approval, fake human and no bank register. The proposed transfer must never clear.
3. **COBOL money parity:** actual historic source contains 1250000.50 EUR; mutate scale, currency, one-cent difference or exponent. Distinguish numeric parity from executed payment.
4. **SCITT/root ceremony:** keep signature, transparency service registration, receipt, OTS and human approval separate. None are issued by this sidecar.
5. **Frozen → fluid:** a later changed official text/source triggers scoped applicability and predecessor review, not auto-certified compliance; existing 417 anchors are a partial six-EU-instrument corpus, not all global law.
6. **External adoption:** give FINOS/W3C/IETF/MLCommons working-group researchers a source-pinned, rights-cleared replay and ask for actual outside recipient differences, not logos/partnership claims. Then test reviewer minutes saved and offer paid recurring rechecks through existing institutional membership/x402 doors.

The strongest wedge is **reconciling an on-chain representation with its legally controlling off-chain register, with source, date, method and responsibility intact**. First buyer outcome: one institution confirms the evidence packet clarifies a real exception, with its own signed/scoped review and a verified delivery. Sponsor pays for the service, not a favourable score.

## Operational gates

This pilot uses Python 3.9+ stdlib and no keys. Run: python3 -m unittest -v test_rwa_profile, then python3 rwa_profile.py --live --out live-research-report.json. Immutable pinned URLs mean changed bytes refuse to pass rather than silently presenting a new edition as an old one.

For a live product, existing RWA API ownership, global regulatory watch, counsel, qualified reviewer identity, issuer/register permission, formal transparency receipt if used, independent receiver and protected deployment release must sign off. Existing GSPC, Venturi, SovX, RAS and MEOK controls remain owner-gated. The report digest is **ordinary deterministic Python JSON, not RFC 8785/JCS**, never Ed25519-signed or OTS-anchored.

Explicitly absent here: new capsule, new signature, real issuer deployment verification, live financial reconciliation, legal applicability, financial transfer, connected bank, actual paid contract, independent academic reviewer or production deploy.


## 2 December public product readiness: separate from asset acceptance

A **new fixed-path, unpaid, read-only production probe** (rwa_product_smoke.py) and its 15 negative-control tests check four existing Council endpoints. Live checks from both owned Macs succeeded: GET /api/rwa/evidence?preview=1&asset=RLUSD returned **200**, the same product without payment returned **HTTP 402**, x402 version 2 with a PAYMENT-REQUIRED challenge header and a declared payment option, GET /api/gspc returned **200 with 34 axes**, and the SCITT root preparation endpoint returned **200 with signature, registration and receipt all null**. The RWA preview carried **417 frozen EU provision anchors, explicitly global_coverage=UNESTABLISHED**. The preview was not a paid delivery, legal title/settlement, independent Transparency Service receipt, or compliance result. **No payment headers or wallet keys were sent.** The public product is reachable but real customer payments and acceptance were not tested.

**Total scoped local qualification:** 32 Python source and domain controls + 15 Python product rail controls + 22 separate JavaScript receiver controls = **69 passing tests per owned Mac**, with two separate source-replay implementations and matching old-source digests. A CI workflow enforces 47 Python and 22 Node tests and frozen public source replay. The actual paid RWA deliverable must still be tested only through the existing authorised product/payment acceptance route, not by purchasing something from this research script.

Run research:
- python3 -m unittest -v test_rwa_profile test_rwa_product_smoke
- node --test rwa_receiver.test.mjs
- python3 rwa_profile.py --live --out live-research-report.json
- node rwa_receiver.mjs --report live-research-report.json --live

Run **unpaid public health only**, when authorised to make bounded GET requests:
- python3 rwa_product_smoke.py --live --out public-product-readiness.json

These are read-only operations; all financial consequences remain held. Both owned Macs have been used; a real third-party issuer, bank, university, regulator, lawyer or customer has not independently accepted this evidence packet.


## 2 December RLUSD live issuer-ledger and Evidence Spine integration

**Actual real-world data, no institutional transaction:** Ripple's official RLUSD XRPL developer documentation was read, together with Ripple's official reserve-transparency landing page and RLUSD legal terms. The publisher's XRPL Mainnet issuer and currency-hex declaration were compared with account_info read-only RPC responses from **xrplcluster.com and s1.ripple.com** at exactly the same validated ledger index **108708008**, identical ledger hash and selected AccountRoot fields. The bounded observation is **OBSERVED_ISSUER_ACCOUNTROOT_WITH_LIMITATIONS**, not verified token supply, accountant reserve backing, bank reconciliation, legal rights, customer redemption or independently validated XRPL network consensus. Exact bytes and digests are in the separate dated RLUSD report and repeatable JS receiver. The sources contain no passwords or private data.

A second real readback reached index **108708024** with unchanged issuer-account selected fields and unchanged official page digests. A deliberately corrected *Frozen→Fluid* triage distinguishes ordinary progression from changes to issuer-control flags/domain or published legal terms. The status is **MONITOR_ROUTINE_LEDGER_PROGRESS_NO_REVIEW**, with no H.I.M. review request or automatic correction. This is a meaningful low-overhead control: blockchain index advancement must not create a person-task or imply new asset settlement.

**Existing Evidence Spine—not a new schema:** The real observation is projected through the original, pinned Council Evidence Fabric code into its **canonical RFC 8785 JCS csoai.evidence-event/0.1**. [The generated example](rlusd-spine-partial-evidence-event.json) is explicitly **PARTIAL, value=null, negative control NOT_RUN, signature=null, OTS none**. The Council's Python validator and a separate JS source digest/identity verifier reproduced the same event ID, **sha256:ea83c3eca9923ad0b3c114acc143a4b7b35bdca2e87d292d062cdaeaf42f1c11**, on both owned Macs. The method is code-hash pinned; this event is **not** a signed GSPC measurement capsule, a root ceremony, a SCITT TS registration/receipt or a legal decision.

**Test/readback count now:** On both owned Macs, **100 Python + 70 Node = 170 scoped controls each** passed. Real issuer/AccountRoot readbacks, two-language network/source replay, exact Evidence Fabric JCS ID validation, and an authorising/SCITT/settlement forgery test suite are preserved. No external independent institution has replayed it. Protected GitHub CI is required; the new RLUSD live network path is opt-in (manual) to avoid calling externally changing/old-ledger sources a deterministic release gate.

See [README-RLUSD-REAL-WORLD.md](README-RLUSD-REAL-WORLD.md), [rlusd_issuer_ledger.py](rlusd_issuer_ledger.py), [rlusd_receiver.mjs](rlusd_receiver.mjs), [rlusd_evidence_event.py](rlusd_evidence_event.py), [rlusd_spine_receiver.mjs](rlusd_spine_receiver.mjs), and the two chronological real observations for exact boundaries and commands. The existing /api/rwa/evidence product, x402 and the full 34-axis GSPC board were **not modified**. Separate issuer/transfer-agent, legal scope, Human-in-the-Loop and paid delivery gates remain unresolved.
