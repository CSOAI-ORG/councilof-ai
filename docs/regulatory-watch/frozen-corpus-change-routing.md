# Frozen corpus change routing

The [operational charter](https://councilof.ai/operational-charter/) governs internal evidence and action. The [Charter-to-GSPC crosswalk](https://councilof.ai/interop/constitutional-charter-gspc-layer0-crosswalk-v1.json) relates selected controls to test and review surfaces. A regulatory crosswalk represents a reviewed relationship with stated scope. It does not determine applicability.

## Baseline

The [frozen manifest](https://councilof.ai/interop/frozen-provision-hashes.json) holds 417 anchors from the initial six EU instruments. The [generated coverage record](https://councilof.ai/mechanism/coverage.json) includes the exact recovery method, 11 length-capped rows and what has a usable measurement relationship.

| Instrument | CELEX | Frozen anchors |
|---|---|---:|
| EU AI Act | 32024R1689 | 126 |
| GDPR | 32016R0679 | 99 |
| Cyber Resilience Act | 32024R2847 | 71 |
| DORA | 32022R2554 | 64 |
| NIS2 | 32022L2555 | 46 |
| CSRD | 32022L2464 | 11 |

The frozen corpus is preserved. Its one deterministic predicate, 12 related measurements, 38 crosswalk-only provisions and 366 hash-only provisions have different evidence meanings. Frameworks such as NIST AI RMF and ISO/IEC 42001 are separate crosswalk sources. Recheck scope and reuse rights before onboarding another source.

## Daily monitoring

The existing Reg-watch job reads the instrument CELEX IDs from the authoritative frozen manifest. Its Cellar adapter projects official relationship references for those subjects while keeping the prior five source checks and their state. The projection holds amendments, proposed amendments, corrections, consolidations and repeals as distinct reference types. First usable fetch establishes a baseline. A change needs matching projections on two usable observations at least ten minutes apart. The runner copies additions and removals into a source event for review. Source errors leave the prior successful baseline intact. A detector crash cannot produce a source-change alert.

The [Publications Office describes Cellar and official data-reuse interfaces](https://eur-lex.europa.eu/content/help/data-reuse/reuse-contents-eurlex-details.html). The [Official Journal](https://eur-lex.europa.eu/content/help/oj/about-oj.html?locale=en) is the authoritative publication. A consolidation is a documentary view. Validate chronology and relationship type against the official notices before deciding impact.

Cellar notices can link a watched act to consolidated editions of related acts. Only a consolidation identifier that identifies the watched act enters that act’s version fingerprint. Targets with unresolved instrument identity do not count as editions. Amendment, proposal, corrigendum and repeal references retain their own relationship types.

## Review and admission

1. Compare the linked official version and affected IDs against the prior text. Record the act type, publication date, applicability date if known, capture digest and any access or licence restriction. Inaccessible text is unresolved.
2. Compare the relevant provision using the pinned normaliser. Use new full-text anchors for material that extends beyond the old length cap. The original root remains available for replay.
3. Follow existing crosswalk and capsule references to affected claims, predicates and customer evidence. Prepare one review request that lists each impacted item, what evidence still applies, and where a rerun is necessary.
4. A qualified human records the disposition and authority for any successor release. Only after remeasurement and acceptance should a signed receipt or public finding supersede the previous version.

The Cellar adapter discovers new relationships for instruments already seeded. Finding unrelated new acts or new standards editions needs source-specific discovery. Use the existing Global Regulatory Watch and approved authority directories and feeds for candidates. Queue each using official identifier, jurisdiction, version, category, source rights and reviewer. Proposals, guidance and standards updates retain their own status. Add a provision-level diff and impact join after the source and version have been verified, then validate that an insertion, deletion, changed effective date, failed fetch and duplicate announcement all route correctly.

## Impact report and live GSPC admission

Confirmed Cellar events now generate an unsigned provision-impact review artifact. It relates the affected instrument to existing frozen IDs, related axes, crosswalks, predicate routes and published capsule sidecar counts. Without a candidate snapshot it flags the whole instrument for review. The same tool accepts a versioned candidate JSONL and identifies same-normaliser digest changes, newly seen references, capped text and missing rows. An absent row is not a repeal and a changed digest is not a legal conclusion. A candidate artifact has no authority to reissue a measurement.

For every GSPC run that carries a current regulatory claim, record the jurisdiction and activity, scoped instrument and provision IDs, authoritative edition and content hash, source check time, effective or transitional status, reviewed applicability and the exact test revision. Hold the current claim if evidence is missing, stale, ambiguous, undergoing a confirmed source change or awaiting competent review. Retain the historical result and version. For a benchmark without a regulatory claim, explicitly record the scope and keep its inference to the measured behaviour. Do not infer a worldwide legal result from geographic registry coverage or add unrelated tests merely to increase the denominator.
