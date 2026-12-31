# EAT — retained input status

Report generated 2026-12-31T10:53:41Z; saved-source liveness is not established.

| Field | Value |
|---|---|
| Discovered queue rows | 16205 |
| Probed identities | 16205 |
| Validated unsigned staged atoms | 8 |
| Retained LIVE/probed sample | 30/31 (0.9677) |
| Earliest retained staged observation | 2026-09-01 |
| Latest retained staged observation | 2026-12-31T10:53:41Z |
| Signature verification | NOT PERFORMED |
| Files with signature text | 8 (not verified signatures) |

## Discovered by kind

| Kind | Count |
|---|---|
| erc8004 | 2106 |
| hf-model | 5179 |
| hf-space | 5174 |
| mcp-server | 671 |
| npm-registry | 2410 |
| xrpl-account | 665 |

## Scope

- A report timestamp is not evidence that the loop ran a fresh probe.
- Non-probe legacy samples are excluded from the reachability denominator: autoeat.swift.census, autoeat.xrpl.twoway.
- `last_signed_batch` stays null: this generator does not verify signatures. Signature-bearing candidates remain explicitly unverified.
- Discovery, reachability, signature verification, model measurement, human approval and training permission remain separate.
- This generator performs no network requests, signing, training or execution approval.
