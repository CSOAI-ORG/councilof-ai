# LuxiEdge corrected-report receipt — R2

**Status:** review candidate, 26 December 2026. Measurement only.

## What was checked

LuxiEdge supplied a previously delivered file for a synthetic inventory-correction exercise, following the [15 December Council operator fixture](https://github.com/CSOAI-ORG/councilof-ai/blob/d8a890deebe99745bfb9b8e64b808f34e552be13/docs/research/inventory-correction-readback-2026-12-15.md). This was a separate exercise from the [8 December signed inference-record comparison](https://github.com/CSOAI-ORG/councilof-ai/blob/33f0f06ef3088f9dbf2db00092c860ca3626fcfe/docs/research/luxiedge-signed-run-comparison-2026-12-08/README.md).

Council's dated 22 December internal receipt record states that Council independently downloaded the supplied copy and obtained the following result:

| Field | Recorded observation |
|---|---|
| Case | CASE-2-CORRECTED-REPORT |
| Report version | R2 |
| Reported dispatch identifier | DSP-6c32c38631e091a6 |
| Partner-reported fixture revision | d8a890deebe99745bfb9b8e64b808f34e552be13 |
| Observed file size | 251 bytes |
| Observed SHA-256 | `ab47abcd9a9c06456ee318eb35152417f09e07897dbb8b653540c30e0d94c87c` |
| Result | Exact-byte match of the received copy to the expected digest |

On 26 December Council rechecked the receipt correspondence and reran its existing offline receiver's 20 synthetic controls on a Mac (Python 3.14.7; receiver source SHA-256 `7d2d9045cb3c9d92d0c19e346c1a60905d3c1488de1e8810f7579c979aeef97e`). All 20 returned their expected outcomes. The local demonstration did not satisfy the partner's pinned digest. That earlier follow-up did not include a new hash calculation over the partner-supplied attachment; the table preserves the 22 December observation.

Later on 26 December 2026, Council performed a fresh byte-length and SHA-256 readback of two existing local downloaded copies of the supplied R2 binary on its M2 Mac. Both were regular files of exactly 251 bytes and each matched `ab47abcd9a9c06456ee318eb35152417f09e07897dbb8b653540c30e0d94c87c`. These duplicate copies are the same supplied artifact, not two independent runs. No binary bytes, private delivery records, new partner acceptance or payment evidence are published or established by this readback.

## Archived independent-recipient readback, recovered 26 December

The private 22 December verification archive was recovered and its six listed members were SHA-256 checked on 26 December. The archived Python normal and optimized results are byte-identical; the separate archived Node result agrees on size, exact attachment hash, embedded digest, version R2, inventory I2, and supersession of R1. This is verification of the retained **receipt records**, not a fresh read of the raw original.

| Archived record | SHA-256 commitment |
|---|---|
| Python result (normal and optimized) | `ef572e3bb7b1754ba072df2a67174c6fcbbb14c5976984fb10f0983df775c759` |
| Separate Node result | `8b10c05bc80d7aa2bf8e687438111ef74ba8c1b8e5c8eb8e45761c535091ac5d` |
| Recomputed embedded digest, as recorded by both | `2c7fdb04b34ef34bb5f7f80f740d6749157f7b03dd6ac1e7f4907c09b6b10bc0` |

The archived Python result records one actual received-copy readback and seven locally mutated negative controls; the archive contains no raw partner attachment, so the historical controls were not freshly rerun against the attachment today. The case and dispatch identifiers are supplied by the partner's correspondence, not cryptographically bound in the binary. Council acted as a separate organizational recipient, not as a neutral third-party institutional evaluator. No raw partner file, private correspondence or private archive is included in this release candidate.

## How to interpret and verify it

A reader with an authorized copy of the original R2 binary may independently check its exact byte length and SHA-256 against the table (for example, use `wc -c` and `shasum -a 256` on that copy). Changing even one byte must cause the digest comparison to fail. The original file and private delivery records are not included here; a reader without the file cannot independently reproduce the byte match. This public summary is a dated receipt record, not a public copy of the underlying binary.

LuxiEdge separately reported that its staging exercise rejected a superseded report, dispatched R2 once after approval, reused the reported dispatch identifier on retry, and obtained the same report bytes on CPU and GPU. Council did not directly observe those staging events; the byte check does not establish the original transport, separate hardware execution, dispatch count, authority to act, payment settlement, production deployment, or customer acceptance.

The recorded scope is one supplied synthetic artifact. There is no GSPC score, coverage claim or general product assurance conclusion. Corrections should be made as a dated amendment retaining the earlier observation.
