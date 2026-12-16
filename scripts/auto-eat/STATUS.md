# EAT — retained input status

Report generated 2026-12-16T01:11:15Z; saved-source liveness is not established.

| Field | Value |
|---|---|
| Discovered queue rows | 14669 |
| Probed identities | 14669 |
| Validated unsigned staged atoms | 8 |
| Retained LIVE/probed sample | 28/34 (0.8235) |
| Earliest retained staged observation | 2026-09-01 |
| Latest retained staged observation | 2026-12-16T01:11:15Z |
| Signature verification | NOT PERFORMED |
| Files with signature text | 8 (not verified signatures) |

## Discovered by kind

| Kind | Count |
|---|---|
| erc8004 | 1935 |
| hf-model | 4608 |
| hf-space | 4594 |
| mcp-server | 669 |
| npm-registry | 2409 |
| xrpl-account | 454 |

## Scope

- A report timestamp is not evidence that the loop ran a fresh probe.
- Non-probe legacy samples are excluded from the reachability denominator: autoeat.swift.census, autoeat.xrpl.twoway.
- `last_signed_batch` stays null: this generator does not verify signatures. Signature-bearing candidates remain explicitly unverified.
- Discovery, reachability, signature verification, model measurement, human approval and training permission remain separate.
- This generator performs no network requests, signing, training or execution approval.
