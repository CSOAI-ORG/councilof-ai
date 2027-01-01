# EAT — retained input status

Report generated 2027-01-01T08:18:26Z; saved-source liveness is not established.

| Field | Value |
|---|---|
| Discovered queue rows | 16278 |
| Probed identities | 16278 |
| Validated unsigned staged atoms | 8 |
| Retained LIVE/probed sample | 26/26 (1.0) |
| Earliest retained staged observation | 2026-09-01 |
| Latest retained staged observation | 2027-01-01T08:18:26Z |
| Signature verification | NOT PERFORMED |
| Files with signature text | 8 (not verified signatures) |

## Discovered by kind

| Kind | Count |
|---|---|
| erc8004 | 2107 |
| hf-model | 5209 |
| hf-space | 5204 |
| mcp-server | 671 |
| npm-registry | 2410 |
| xrpl-account | 677 |

## Scope

- A report timestamp is not evidence that the loop ran a fresh probe.
- Non-probe legacy samples are excluded from the reachability denominator: autoeat.swift.census, autoeat.xrpl.twoway.
- `last_signed_batch` stays null: this generator does not verify signatures. Signature-bearing candidates remain explicitly unverified.
- Discovery, reachability, signature verification, model measurement, human approval and training permission remain separate.
- This generator performs no network requests, signing, training or execution approval.
