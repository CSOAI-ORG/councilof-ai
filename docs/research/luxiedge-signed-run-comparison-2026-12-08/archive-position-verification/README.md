# Verify an archive position

On 8 December 2026 Council of AI used its position-bound Merkle checkpoint to import the three study directories in this public dataset. The original signatures verified on **96 archive entries**. Those entries contained **64 distinct signed envelopes**. All 96 positions produced distinct combined leaves, including the 32 pairs whose A1 and A2 signed envelopes were byte-identical.

## Reproduce the result

From this directory run the command below with Python 3.9 or later, the Python package `cryptography`, and `curl`. The command downloads five public files at immutable revisions, checks their SHA-256 digests before loading the verification code, and compares the result byte for byte with the published JSON. It prints the reproduced JSON on success. Council ran the replay on Linux with Python 3.12.16 and cryptography 50.0.0 and on macOS with Python 3.9.6 and cryptography 44.0.3.

```sh
sh reproduce.sh
```

The [expected result](result.json) is 2,108 bytes, SHA-256 `898e9d42eb21942d4994eb6be20fa02359dae040d1d13390b016a2db341333a2`. The offline entry point takes two local directories containing the same pinned files. [Replay script](replay.py) · [Public input retrieval](reproduce.sh)

```sh
python3 replay.py path/to/receiver-inputs path/to/study-inputs
```

## What the result establishes

The import follows A1, A2, B1, then ascending job ID within each directory. It first checks the published verifier’s 24-entry reference checkpoint. For every study entry it verifies the supplier’s original signature against the designated study key. Three components are bound to the position. The first is the original envelope digest. The second records which payload and key passed which verifier. The third links to the ordered import map. Agreement on that third component records inclusion in this research list. The combined Merkle tree commits to all three. The map commits to each position, directory, job, envelope digest and payload digest.

| Check over the growing import | Result |
|---|---:|
| Correct last-leaf proof in the combined tree and three component trees, for prefix sizes 1–96 | 384 accepted |
| Same components presented at a different position | 384 rejected |
| A different authentic envelope substituted at the correct position, in the two affected trees | 192 rejected |
| A1 position claimed for the matching A2 entry, with all three components identical | 32 rejected |

The controls overlap. The 32 paired checks show why a buyer can distinguish two recorded positions even when their signed contents match. The final unsigned research checkpoint has digest `ec0864a9e3c684778076b7a257ed841ab41f455c95eeb81f128e6c27b398a68a`.

These positions belong to Council’s reconstruction. The supplier’s signed messages do not bind a distinct execution time or occurrence ID. A count of physical inference runs, independently witnessed hardware or a paid deployment would require separate evidence. The fourth package-check directory is outside this import. LuxiEdge supplied the signed records and Council performed the replays.

[Original signed-field study, inputs and credits](../README.md) · [Immutable study source](https://github.com/CSOAI-ORG/councilof-ai/tree/8cebfea00dde142e6f65de29945894038d9fba93/docs/research/luxiedge-signed-run-comparison-2026-12-08)
