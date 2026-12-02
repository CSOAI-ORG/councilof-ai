# RLUSD October 2026 reserve report → XRPL observation → Evidence Spine → temporal regulation
**Council of AI · 2 December 2026 · research only · existing PR #5201**

This study adds a genuine issuer-hosted financial disclosure, independent publisher/ledger observations, temporal-regulation source statuses, and a cross-object Evidence Spine graph to the existing RWA work. It is NOT an issuer integration, legal opinion, fund audit, paid service, official GSPC measurement, root ceremony or SCITT registration.

## 1. Original PDF and independent arithmetic

Official PDF: https://cdn.sanity.io/files/ior4a5y3/production/cde668014d46ea16250f8eda81d4785b87f31105.pdf/RLUSD_Attestation_Report_-_October_2026%20Final.pdf

Ripple publisher: https://ripple.com/products/stablecoin/transparency/

The 6-page original was fetched and SHA-256 verified at **68f1d59b65a2c3d93e6bcf8c1c5c3731451d3854d25588f09384be7bd6d9fcc3** (662,780 bytes). Independent Accountant's Report dated **23 November 2026**; observation dates **13 and 30 October 2026 at 5 p.m. ET**. The asset-class table on PDF page 6 was **visually inspected and manually transcribed**. Source arithmetic was independently recalculated, NOT its bank accounts or accountant signing key.

| As-of | Reported units outstanding on approved networks | T-bills | Government MMFs | Cash deposits | Reserve total | Surplus | Coverage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Oct 13 | 2,395,845,163 | $1,651,839,310 | $536,849,429 | $335,591,753 | $2,524,280,492 | $128,435,329 | 105.3608% |
| Oct 30 | 2,431,297,558 | $1,791,207,637 | $379,268,055 | $393,335,074 | $2,563,810,766 | $132,513,208 | 105.4503% |

Frozen units **304,308 and 40,845,373** respectively are **already included** in outstanding; do not subtract them to inflate coverage. The later publisher dashboard was as-of 26 November, a separate observation without accountant-period identity.

The October report covers ALL NYDFS-approved networks, not the one XRPL AccountRoot we observed on **2 December**, at validated ledger index **108708008**. The AccountRoot proves metadata agreement of two RPC endpoints, NOT all-network token supply. Date gap **33 days**, report publication delay **24 days**. The correct outcome is **HOLD_SCOPE_AND_TIME_NOT_COMPARABLE**. A reported 105.4503% ratio on Oct 30 is not current Dec 2 backing, a legal redemption guarantee or collateral eligibility.

## 2. Regulatory source status is not applicability

Four source records are typed in rwa-regulatory-temporal-sources.json and validated in rwa_regulatory_status.py:

- **NYDFS 2022 guidance**: issued; latest version/current applicability requires qualified recheck. HTML was HTTP 200 but exact byte digest drifted on follow-up. A byte change does not establish substantive law amendment.
- **NYDFS Part 202 (2026)**: proposed rule, official PDF returned **403** in this runtime, so it remains UNCHECKABLE and NOT a currently proven adopted regulation.
- **US federal OCC GENIUS Act implementing final rule**, published 23 Oct 2026: official text says effective **18 January 2027**, not yet effective on 2 Dec. Entity-level applicability requires separate review.
- **UK FCA cryptoassets regime**: planned commencement **25 October 2027**. Not a current US-stablecoin rule; HTML source bytes drifted on later read.

Sources: https://www.dfs.ny.gov/industry_guidance/industry_letters/il20220608_issuance_stablecoins ; https://www.dfs.ny.gov/system/files/documents/2026/06/rppd-23reg202-text_0.pdf ; https://www.govinfo.gov/content/pkg/FR-2026-10-23/html/2026-21706.htm ; https://www.fca.org.uk/firms/new-regime-cryptoasset-regulation .

The Council's 417 frozen EU provisions are not a universal law corpus or automatic US-RLUSD legal compliance verdict. Dates, jurisdiction, effective version, activity, institution and subject-specific conditions are separate fields requiring a qualified human.

## 3. Existing canonical Evidence Spine, not a new standard

The original SHA-pinned packages/evidence-fabric/event.py (RFC8785/JCS) created THREE unsigned csoai.evidence-event/0.1 events:

1. Publisher issuer + pinned XRPL AccountRoot, event **sha256:ea83c3eca9923ad0b3c114acc143a4b7b35bdca2e87d292d062cdaeaf42f1c11**, PARTIAL.
2. Original issuer-hosted October financial report with reproduced source hash and table arithmetic, event **sha256:61d8fae6c7d919e73e938f18555baa69f5189dd3dacdeacb905bd12289a75b45**, PARTIAL.
3. Cross-network / different-date reconciliation not established, event **sha256:9349d81f40453f297245f8f761591c23d5cbda510dd76125520379d7444445b6**, UNCHECKABLE.

Unsigned three-node, two-dependency graph **plain JCS SHA256 d9085520eb383f6ef6b1fd0fb923cf91e399f825eb6dea1eadf0c1b800361555**. The graph hash is NOT a signed Merkle root, OTS witness, RFC9942 receipt or independently authenticated principal. Edges mean dependency for comparison, never issuer ownership, legal supersession or asset settlement. Python canonical validator and independently written JS receiver reproduce IDs/graph and reject scope/authority mutations.

## 4. Three-arm comparison, no fabricated empirical claim

30 authored cases: 12 source-bound to real observed issuer/ledger/report/regulatory facts, 18 authored negative controls; 7 narrow supportable observations and 23 unsupported broad assertions.

| Authored policy | False supported claims among 23 unsupportable fixtures |
| --- | ---: |
| DIGEST_ONLY | 22 |
| AXIS_AND_SCOPE (adds asset/network/date/method) | 13 |
| REFEREE_AUTHORITY_AND_EFFECT (also fail-closed control/human/effect) | 0 |

This is a deterministic **author-designed rule comparison, not blinded/held-out real-world safety performance or an LLM uplift study**. It does not instantiate a real institution-qualified human. Arbitrary Boolean claims of human approval never grant operational permission. For actual science, pre-register a blinded held-out set with independently operated financial exception logs and calibrated abstention, and measure false-holds, false-clears, reviewer minutes and cost.

## 5. Integrations and independent acceptance

GSPC applicable axes → original Venturi measurement method and independent referee → Evidence Spine JCS data → separate owner-approved signing/transparency service if actually issued → Layer O/Harness X real authority → MEOK H.I.M. authorised institution principal → independently witnessed actual effect → Reaction/Claim Maintenance correction and watch → existing RWA plugin/RAS/x402/membership delivery.

**No external bank/issuer/custodian/university or standards body has accepted this profile.** A legitimate institute must independently return the exact source, cross-object event ID and discrepancy, supply legally permitted issuer/register/cash evidence, and identify measurable efficiency. Free verification remains free, fees purchase recurring supported operations—not favourable ratings, token title, legal judgments or a fake SCITT receipt.

RFC 9943 is the SCITT architecture, RFC 9942 is a COSE receipt spec; the Council Measurement Capsule -01 remains an individual experimental Internet-Draft, not an RFC. FINOS CDM tokenized asset models are a potential downstream fieldmap; the graph is not accepted CDM conformance.

## 6. Reproduce with existing repo

Python 3.9+ and Node 22+. Core tests in CI run without external credentials. Optional manual issuer PDF fetching is an external read-only source integrity check:

- Python: python3 -m unittest discover -s research/rwa-evidence-sufficiency-2026-12-02 -p test_*.py
- JS: node --test research/rwa-evidence-sufficiency-2026-12-02/*.test.mjs
- PDF integrity: python3 rwa_reserve_temporal.py --scope rlusd-oct2026-attestation-scope.json --rlusd rlusd-actual-issuer-accountroot.json --out /tmp/reserve-join.json --fetch-pdf
- Regulatory status: python3 rwa_regulatory_status.py --manifest rwa-regulatory-temporal-sources.json --out /tmp/regulatory-status.json
- Three policies: python3 rwa_three_arm_experiment.py --attestation rlusd-oct2026-attestation-scope.json --rlusd rlusd-actual-issuer-accountroot.json --regulation rwa-regulatory-temporal-sources.json --out /tmp/referee-arms.json
- Event graph: python3 rwa_evidence_thread.py --attestation rlusd-oct2026-attestation-scope.json --rlusd rlusd-actual-issuer-accountroot.json --regulation rwa-regulatory-temporal-sources.json --accountroot-event rlusd-spine-partial-evidence-event.json --fabric ../../packages/evidence-fabric/event.py --out /tmp/thread.json
- Independent receiver: node rwa_temporal_graph_receiver.mjs --thread /tmp/thread.json

Do not upload the copyrighted PDF into this repository, attribute fake professional approvals, mutate signed history or deploy without the existing release and legal/ethics/financial owners.
