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

## Verify what an individual axis receiver got

The replay kit on the [Council evidence page](https://councilof.ai/traction/#receiver-replay) compares downstream readers. This companion checks the signed upstream board and individual responses. Put `board.json`, one `axis-<id>.json` per board row, `did.json` and `corrections.json` in a snapshot directory. The first two come from `responses.zip` in the kit or from the same retrieval window on `/api/gspc` and `/api/gspc?axis=<id>`. Fetch the identity from `https://csoai.org/.well-known/did.json` and the ledger from `https://councilof.ai/api/corrections`. Run:

```sh
node measurement/experiments/reaction-bridge/live-receiver/verify-axis-delivery.mjs snapshot > receiver.json
```

A match requires a valid response signature under the pinned publisher key, an exact axis row, matching schema and measurement date metadata, and the expected scoped quotation policy. A held row must point to one resolved correction in the signed ledger. A mismatch exits with status 1. Compare the source hashes before attributing differences to a receiver. The source responses can change between reads.

On 5 December 2026, the frozen December kit and a fresh public capture each matched 34 of 34 signed rows. Each preserved 12 quotation holds and resolved all 12 correction references. The two reads shared the same board bytes. A valid signed Safety response substituted for Governance triggered review because the requested row and hold were absent. A changed limitation under the original signature also triggered review. The [capture result](axis-delivery-2026-12-05.json) retains input hashes and row outcomes for the fresh pass.

These are Council-operated checks of publisher evidence and policy propagation. A matched held row stays held. General freshness remains the live watcher's separate decision. The 5 December watch returned `REVIEW_REQUIRED` with valid board, ledger, index and proof checks and carried or not-updated sources.
