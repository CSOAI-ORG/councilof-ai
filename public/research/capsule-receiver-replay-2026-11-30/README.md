# Replaying a measurement capsule and a corrected claim

Technical research note · Council of AI · 30 November 2026

## Research question

Can a receiver distinguish historical record integrity, a newer proof artifact and a reason to stop using a quoted figure? This first-party experiment uses two separate public examples. The A2A archive tests batch reconstruction and mirror identity. Council correction C-2026-1120-03 tests a receiver's response to a documented error in one Council statistic. That correction does not amend the A2A archive.

## Results

| Test | Observation |
| --- | --- |
| Reconstruct the historical A2A batch | The specification-based checker by Xinghua Zhao reproduced 33 canonical lines and identifiers, the reported 13 VERIFIED, 12 UNCHECKABLE and 8 FAILED states and the exact RFC 9162 root. Duplicating the final leaf changed the root. The states describe the archived instrument outputs. |
| Compare exact bytes across the website, GitHub and Hugging Face | The compressed data, batch record, leaf list and signature envelope matched all 12 reads. The website and GitHub returned the same detached timestamp receipt. The pinned Hugging Face revision returned an earlier receipt. All three receipts bind the same exact batch record digest. |
| Inspect each timestamp receipt | The website and GitHub receipts contain Bitcoin block-header attestations and calendar-pending entries. The Hugging Face receipt contains calendar-pending entries. This replay checked the digest and parsed the attestations. Independent Bitcoin header and chain verification is outside this experiment. |
| Reopen the corrected statistic | The 182 historical rows resolve to 91 claim/subject/source/text identities at 37 source URLs. Twenty-five identities share a maximum capture time across two rows and agree on the outcome. Reversing both inputs preserved the result. |
| Compare the two captures | Forty of the 91 row outcomes differ across 22 source URLs. Eleven differences cluster at the three highest-count URLs. The candidate reports 87 comparable claims across 35 URLs and remains ineligible for board admission. Differences reflect the recorded observations and method; underlying source edits were not independently adjudicated. |

The receiver fixture returns **HOLD_RELIANCE_ON_ORIGINAL_FIGURE**. It preserves the source records and shows the observed differences. The live board still displays the historical n = 174 with the published limitation; this replay supplies no new admission result. The seven controls cover input order, contradictory rows at the same time, different claim wording, duplicate identity, unsupported promotion, an unavailable file and changed bytes.

## Reproduce the correction

Download the [28 October source](https://councilof.ai/interop/claim-maintenance-wave-2026-10-28.json) and the [30 October source](https://councilof.ai/interop/claim-maintenance-wave-2026-10-30.json) into one directory with their original filenames. Run `python3 replay.py /path/to/input-directory`. The program requires Python 3's standard library. It checks both file digests before parsing, and exit status 2 records an uncheckable input. The result is a research fixture decision from Council. Outside use, human approval and observed downstream action remain unmeasured.

For the other half of the experiment, use the [pinned A2A checker and instructions](https://github.com/zhaoxinghua09-cell/independent-recomputations/tree/5a20a98a9553fe3a007f500ddf204ff1567d6efe#2-a-measurement-capsule-batch). [Original batch and methods](https://councilof.ai/measurement-capsules/v0.2/) · [Public corrections ledger](https://councilof.ai/api/corrections)

## Extend the same test across jurisdictions

A source-readiness check read seven of eight selected public authority discovery surfaces. The EUR-Lex help-page read returned HTTP 202 with an empty body. The separate Publications Office Cellar record for 32026R1744 returned valid RDF containing the outbound amendment relation to 32024R1689. The seven other observations cover the UK, Canada, United States, Japan, Australia, Brazil and South Africa. These are dated observations of discovery surfaces. Every jurisdiction's article-level coverage remains unmeasured in this test.

Reuse the existing regulatory watch and research discovery collector. For each candidate, preserve the publishing authority, jurisdiction, language, stable instrument and provision IDs, publication and effect dates, pinned edition digest, and supersession relation. Test one known change, one scheduled-but-not-yet-effective change, one unchanged control and one unavailable source per authority. Require agreement on the affected provision and evidence state before a receiver acts. Keep source discovery, instrument version, legal applicability and the measured behaviour separate.

## Receiver interoperability

Use the [Council Measurement Capsules draft](https://datatracker.ietf.org/doc/draft-templeman-scitt-measurement-capsule/) for observed-versus-declared evidence and [RFC 9943](https://www.rfc-editor.org/rfc/rfc9943.html) for the SCITT architecture. A Figure Statement can carry a publisher's assertion. The capsule can carry the measurer's observation. The correction points to the replacement or the reason for a hold. A separate decision record can show what the recipient decided and what happened. Keep independent reproduction, issuer authentication and authority for an action visible as separate results. [Figure Statements Internet-Draft](https://datatracker.ietf.org/doc/html/draft-yetis-scitt-figure-receipts-00) · [Decision Provenance Internet-Draft](https://datatracker.ietf.org/doc/html/draft-lemonnier-scitt-decision-provenance-02)
