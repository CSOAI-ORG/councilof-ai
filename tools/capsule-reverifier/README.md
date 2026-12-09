# Capsule re-verifier

Two separately written programs that recompute the published measurement-capsule index from its public files.

They check bytes, digests, Merkle roots, counts and signatures. They say nothing about whether any measurement is correct. They are written and run by the same organisation as the producer, so this is a second code path and not an independent party. They read public files only, sign nothing and publish nothing.

## What is checked (94 checks on the index of 30 Nov 2026)

- `index.json` has the digest named in the signed payload.
- The index signature (Ed25519, `did:web:csoai.org#board-attestation-1`) verifies, and the live key equals a pinned key digest.
- The signed payload's batch and capsule counts equal the index.
- Per batch: record digest, record signature, capsule file digest, line count equal to the signed count, ids strictly ascending (so no repeats), every `capsule_id` recomputed from the stored bytes, and the RFC 9162 Merkle root.
- Both index roots: over the union of all ids, and over the batch roots sorted ascending.
- The tree-size rule on a fixed sample of real audit paths: each path verifies at the signed count; where the same path also verifies under another size, that reading is rejected; no path verifies at another index at the signed count.

The tree-size rule exists because an RFC 9162 audit path does not carry its own tree size. Bassem Kudsi, Orie Steele, Konrad Gruszka and Mark Atwood established this on the IETF SCITT and COSE lists in November and December 2026.

## Two implementations

| File | Language | Dependencies |
|---|---|---|
| `capsule_reverify.py` | Python | standard library only (Ed25519 verification is RFC 8032 reference arithmetic) |
| `worker/core.mjs` | JavaScript | `node:crypto`, WebCrypto |

Each writes a report with the same `comparable` object and its SHA-256. Equal digests mean both recomputed the same roots, counts and check outcomes.

## Results

First runs, 5 Dec 2026 (`evidence/2026-12-05/`): four runs, two implementations, four runtimes. Each returned MATCH on 94 of 94 checks, recomputed 10,629 of 10,629 capsule ids, and produced the same comparable digest.

| Implementation | Runtime | Outcome |
|---|---|---|
| Python | macOS arm64 | MATCH, 94 of 94 |
| JavaScript | Node on macOS arm64 | MATCH, 94 of 94 |
| JavaScript | Cloudflare Workers, scheduled | MATCH, 94 of 94 |
| Python | OpenShift, UBI 9 Python 3.12 image pinned by digest | MATCH, 94 of 94 |

Scheduled runs, 5 to 8 Dec 2026 (`evidence/2026-12-08/cloudflare-worker-runs.csv`): 15 Cloudflare runs, 15 MATCH, one digest throughout. The OpenShift runs for the same period were not read: the cluster login had expired.

Mutation controls (`selftest_mutations.py`): the clean copy matches and 8 of 8 deliberate changes are caught (a changed capsule body, a dropped capsule, swapped lines, a repeated capsule, an edited signed count, a changed signature byte, a swapped key, a changed index byte).

Observation from the same runs: the index served by councilof.ai stayed at as_of 30 Nov 2026 for the whole period.

## Limits

- Self-run and unsigned. Same organisation as the producer.
- The size-rule sample is 154 paths per run, chosen deterministically from the index digest. The full set (10,628 of 10,629 real paths also verify under another size when the size is free) was measured once on 4 Dec 2026.
- The key is read from `csoai.org` at run time and compared with a pinned digest. A key rotation shows as a mismatch until the pin is updated.
- The OpenShift evidence file is the job's summary line; full reports stay on the namespace volume.
- An unchanged index gives an unchanged result. 15 matching runs on the same bytes show the service runs, not 15 independent confirmations.

## Run

```
python3 capsule_reverify.py --out report.json     # exit 0 MATCH, 1 MISMATCH, 2 source unreadable
python3 selftest_mutations.py
node worker/cli.mjs
```

Scheduled copies: Cloudflare Worker `capsule-reverifier` (no public route; reports in D1 table `runs`) and OpenShift CronJob `capsule-reverify` (reports on PVC `capsule-reverify-reports`), each every six hours. Config: `worker/wrangler.toml`, `openshift/capsule-reverify.yaml`.
