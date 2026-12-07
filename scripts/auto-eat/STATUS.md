# EAT — retained input status

Report generated 2026-12-07T21:53:17Z; saved-source liveness is not established.

| Field | Value |
|---|---|
| Discovered queue rows | 14300 |
| Probed identities | 14300 |
| Validated unsigned staged atoms | 8 |
| Retained LIVE/probed sample | 30/34 (0.8824) |
| Earliest retained staged observation | 2026-09-01 |
| Latest retained staged observation | 2026-12-07T21:53:17Z |
| Signature verification | NOT PERFORMED |
| Files with signature text | 8 (not verified signatures) |

## Discovered by kind

| Kind | Count |
|---|---|
| erc8004 | 1870 |
| hf-model | 4478 |
| hf-space | 4464 |
| mcp-server | 669 |
| npm-registry | 2409 |
| xrpl-account | 410 |

## Scope

- A report timestamp is not evidence that the loop ran a fresh probe.
- Non-probe legacy samples are excluded from the reachability denominator: autoeat.swift.census, autoeat.xrpl.twoway.
- `last_signed_batch` stays null: this generator does not verify signatures. Signature-bearing candidates remain explicitly unverified.
- Discovery, reachability, signature verification, model measurement, human approval and training permission remain separate.
- This generator performs no network requests, signing, training or execution approval.
