# GSPC live evidence receiver

Use this local CLI to poll the existing Council GSPC board, corrections ledger, capsule index, timestamp material and board identity. It emits JSON Lines for another operator to inspect. It also passes the observation into the existing MEOK reaction review evaluator.

From the repository root, with Node 22 or later and curl:

```sh
node measurement/experiments/reaction-bridge/live-receiver/watch.mjs
node measurement/experiments/reaction-bridge/live-receiver/watch.mjs 6 60 > receiver.ndjson
node --test measurement/experiments/reaction-bridge/*.test.mjs measurement/experiments/reaction-bridge/live-receiver/*.test.mjs
```

Pass a sample count from 1 to 120 and seconds between polls from 15 to 3600. A live poll reads seven fixed public HTTPS URLs. Each line carries the observation time, raw source SHA-256 hashes, changed-source names, integrity checks, quotation holds and adapter freshness. The daily-index policy accepts the current or previous UTC date. The detached timestamp check covers the file commitment. Calendar or Bitcoin attestation is publisher-reported in these data.

`changedSources` compares observed bytes with the most recent bytes available for each source in the run. Sources without bytes for the current poll appear in `unobservedSources`. `lastObservedSourceDigests` holds the comparison baseline across missed polls. It carries no freshness or integrity verdict for the current poll.

| State | Meaning |
| --- | --- |
| VERIFIED_SNAPSHOT | Required byte and signature checks pass, the index is within the daily window, displayed holds resolve to their corrections, and reported adapter freshness passes. |
| REVIEW_REQUIRED | Source signatures and commitments pass, with a freshness gap or an unresolved quotation control. |
| INTEGRITY_FAILED | A signature or proof commitment failed. |
| SOURCE_UNOBSERVABLE | A required feed could not be read, parsed or projected. |

A watch finishes with code 1 if any sample has an integrity or observation failure, or 2 for invalid arguments. Review statuses are available in JSON. A key rotation requires independent confirmation and a change to the receiver’s pinned key.

The MEOK review has observation and method hashes. Human approval, executor authority, effect and independent receiver acceptance remain unknown. The watch has no payment, signer, execution or deployment path. It does not create a GSPC score or certify a financial instrument. A persistent alert service would need a separate consumer with a delivery receipt and an accountable operator.

For an outside comparison, record the exact code revision and report source digests, held axes, adapter states and disagreements. A reviewer can compare the same references in the [live GSPC board](https://councilof.ai/api/gspc) and [corrections ledger](https://councilof.ai/corrections/).
