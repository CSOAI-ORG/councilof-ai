# EAT — retained input status

Report generated 2027-01-02T11:30:18Z; saved-source liveness is not established.

| Field | Value |
|---|---|
| Discovered queue rows | 16373 |
| Probed identities | 16373 |
| Validated unsigned staged atoms | 8 |
| Retained LIVE/probed sample | 25/25 (1.0) |
| Earliest retained staged observation | 2026-09-01 |
| Latest retained staged observation | 2027-01-02T11:30:18Z |
| Signature verification | NOT PERFORMED |
| Files with signature text | 8 (not verified signatures) |

## Discovered by kind

| Kind | Count |
|---|---|
| erc8004 | 2112 |
| hf-model | 5248 |
| hf-space | 5243 |
| mcp-server | 671 |
| npm-registry | 2410 |
| xrpl-account | 689 |

## Scope

- A report timestamp is not evidence that the loop ran a fresh probe.
- Non-probe legacy samples are excluded from the reachability denominator: autoeat.swift.census, autoeat.xrpl.twoway.
- `last_signed_batch` stays null: this generator does not verify signatures. Signature-bearing candidates remain explicitly unverified.
- Discovery, reachability, signature verification, model measurement, human approval and training permission remain separate.
- This generator performs no network requests, signing, training or execution approval.
