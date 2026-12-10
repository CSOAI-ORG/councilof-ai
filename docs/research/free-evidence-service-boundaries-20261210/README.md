# Free evidence, paid services: cross-lane acceptance control (10 December 2026)

**Status: research-only, synthetic, zero paid calls, no new production route or authority.**

This narrowly scoped reference case combines the existing blinded 20-case buyer scorer with test states for portable evidence, lineage verdicts, human authority, recipient acknowledgement, and separately accounted commercial fulfilment.

## Why

Evidence and its independent verification remain **free**, regardless of whether a customer buys a service. Commercial work consists of a separately scoped human-led investigation, correction, integration, ongoing review, or evidence delivery. A payment response is not proof of permission, delivery, recipient acceptance, or fresh measurement. No automatic retry is permitted when settlement is unknown.

The previous detached synthetic experiment coupled the evidence decision too tightly to a settled payment. This pack expressly removes that coupling and should be treated as a *research correction*, not an automatic production migration.

## Run

From this directory in an ordinary checkout, using Python 3.9+ standard library:

```sh
python3 -m unittest -v test_cross_lane.py
python3 cross_lane.py > cross-lane-synthetic-results.json
```

The test imports **the existing Council** `docs/research/buyer-blind-score-2026-12-07/score.py` using the actual checkout. It does **not** duplicate or replace the buyer scorer. If run outside that checkout, the integration test explicitly skips; it must not be counted as a pass.

The 36-case factorial is *3 lineage x 3 declared mandate x 2 freshness x 2 payment states*. The deliberately unsafe comparator produces 17 false allow labels; 2 synthetic states have the prerequisites to be **reviewable only**, one paid and one unpaid. The result never authorises a real human, executor or transaction. Full test success does not establish security assurance or independent customer acceptance.

## Trust/rights and owner gates

- `digest` uses reproducible synthetic JSON, **not RFC 8785**, a valid signature, identity verification or a real Measurement Capsule.
- The identity and mandate attributes are declared **mock booleans/labels**, not authentication.
- Out-of-domain models, source data, datasets, customer files, private keys and settlement records are absent.
- No external code, model weights or private customer information are vendored. Existing code and dataset usage rights remain separately governed.
- Stage accounting separates request, accepted scope, evidence delivery, receiving-party acknowledgement, settlement claim and repeat request. `SETTLED` remains an **unverified fixture claim**.
- W15/W16: owner must qualify source, root, signature, stale rejection and predecessor links with canonical controls.
- W21/W31: buyer and receiver owners must freeze private expectations, record the independent received bytes and disposition, measure reviewer time, and obtain budget decision separately.
- W28: upstream x402 reviewers own method adoption; first-party fixtures and this toy lab are not protocol conformance.
- W17/W18: MEOK must use its **real** dependency graph and actual authorised decision/effect receipts; synthetic pruning is not proof of savings.
- No automatic merge, deployment, signing, payment, outbound message or source admission follows from this research PR.

## Related retained originals

- [Buyer scorer and instructions](https://github.com/CSOAI-ORG/councilof-ai/tree/bf446055cb96a9776a2aa251e96c892d11ff492c/docs/research/buyer-blind-score-2026-12-07)
- [Signed-statement and settlement research](https://github.com/CSOAI-ORG/councilof-ai/pull/5363)
- [x402 Foundation measurement-profile review](https://github.com/x402-foundation/x402/pull/4563)
- [Red Hat Research lineage-verdict draft](https://github.com/RedHatResearch/aibom-security/pull/100)

Review owners should independently classify **free verification, source acceptance, human authority, delivery, payment and repeat use**, not promote one status from another.
