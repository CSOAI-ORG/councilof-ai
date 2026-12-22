# What survives a GSPC board read, and what permits an action?

**Council engineering report · 2 December 2026 · first-party reproduction**

Two public readers consumed one frozen Council board. Folio returned the original name and status for all 34 individually requested axes. The full-board SKYGRID reader accepted the response but exposed no axis rows. A second experiment reproduced another author's authority harness. All 22 decisions matched the contributor's saved run, including three simulated approval holds with zero callbacks.

## Reader experiment

The test unit was a named axis from a single captured full board. We replaced network transport with the saved JSON and invoked each project's own reader on Node 24.22.3, Linux x64. This is a deterministic case study. No model, wallet, paid API, human vote or production consumer was involved. Timing and operating cost were not measured.

| Input | Consumer | Observed output |
|---|---|---|
| Frozen 34-axis board | Folio overview | Five selected axes |
| Each of 34 names requested separately | Folio | 34 names and statuses matched |
| Unknown name | Folio | bad_args |
| Full board with 34 axes | SKYGRID | HTTP 200, read_verified, axis null |
| Wrong schema label | SKYGRID | HTTP 502, blocked |
| Schema label alone | SKYGRID | HTTP 200, read_verified, axis null |

SKYGRID projects the singular field `axis`. The full-board response carries the plural `axes`. The finding concerns this full-board call. No axis-specific SKYGRID response was measured. All three SKYGRID observations left execution disabled. The results are from Council replaying the code. They do not measure the other operators' traffic or revenue.

**Practical change for Council and MEOK.** A recipient asking for axes needs a count and the identities of the received rows. A schema match is useful evidence about format. A complete delivery additionally needs the requested content. In a MEOK preview, display requested count, received count, source date and omitted fields before a user saves or accepts a job. Treat missing content as incomplete. Keep human approval and payment receipt as later, separately evidenced events. This reader replay provides a regression fixture for that proposed change.

## Authority experiment and DIF relevance

Question: can a separate Council environment reproduce the 22 fixture decisions, callback counts and controls published for the Trust KR task force? The experiment used the upstream harness unchanged. Its original expected outcomes predate this run. The reader experiments above were exploratory.

| Normalised scenario outcome | Cases | Executed callbacks |
|---|---:|---:|
| Allow | 4 | 4 |
| Deny or block | 15 | 0 |
| Require approval | 3 | 0 |

Five upstream suites passed 3, 3, 12, 12 and 10 tests respectively, with zero skips. Suite coverage overlaps the scenario table. All 21 published manifest entries verified before setup. Compared with the contributor's 13 November assessment, only the run timestamp and Node version differ. The two failing-behaviour controls were detected. A separate direct, unguarded callback remained callable. The examples require all consequential paths to pass through the guard.

**Delegated authority.** L06, L07 and L08 each denied and executed zero callbacks for revoked, stale and unavailable status. L09 and L10 held missing or mismatched approval. L11 executed once with a matching **simulated** approval. For a DIF comparison these are evidence about a verifier's local decision after receiving a fixture. Authenticated propagation of revocation, cache behaviour across a network partition, real human identity and durable resource-side enforcement remain unmeasured. A second implementation with an independently observed resource callback would test that next boundary.

## Reproduce and challenge

The raw [assessment](atp/assessment.json), five TAP logs under `atp/`, [reader outcomes](readers.json), compressed input and [replay code](replay.mjs) accompany this report. Source dates and software revisions belong to the individual observations.

1. Check out [ATP Core](https://github.com/agent-trust-protocol/atp-core/tree/29c8ce870152cbc28a5161f6b16e4f36257e1580/examples/trust-demonstration) at the linked commit. In that example run `sha256sum -c SHA256SUMS`, `bash setup.sh`, then `node run.mjs source/atp-core`. Setup pins implementation f4ced09aaad2c10fc371fc8e7a0cde642984790f and installs locked dependencies with lifecycle scripts disabled. Council used npm 11.19.1.
2. Check out [SKYGRID](https://github.com/MVPuknowme/Aura-core/tree/b8c474970df9b5436f5ece265c999d9d8d0ebbec) and [Folio](https://github.com/Shriniwas410/2026-Fall-MSAI-630-Project/tree/551f7db408f5e78f0b9216f9a0b3dc36eb7efa93) in a disposable directory. Folio initialises its local SQLite file on import. Decompress the snapshot with `gzip -dc board.json.gz > board.json`.
3. Run `node replay.mjs /path/to/Aura-core/api/skygrid/gspc.mjs /path/to/Folio/server/sources.js board.json` and compare the JSON with readers.json. The uncompressed input SHA-256 is 040c40e342a04e3b63fd684b73061395e294d24cd6416a17d463db226aa963fb.
4. Report differences with the affected row, exact source revision and observed result. Revise this versioned report through a pull request. The [task-force request](https://github.com/w3c-cg/aikr/issues/29) and [DIF evaluation preview](https://identity.foundation/delegated-authority-evaluations/) describe the wider questions. Council performed this rerun in its own capacity. Any community-group status change belongs to that group.

## MEOK public workspace check

The publicly served client sent a public board question to Council's deterministic Ask endpoint. It received a terminal event, serialised the unsigned transcript and reopened it. Replacing only the stored SHA-256 with 64 zeroes caused a digest error, as expected. [Observed result](meok-result.json) records the software hash, UTC time, stream size and outcomes. To repeat, download https://meok.ai/meok-workspace.js as a local CommonJS file, then run `node meok-replay.cjs /path/to/workspace.cjs`. The live stream varies across runs. This demonstrates self-consistency of a saved result. The reader experiment above demonstrates why a separate content check is needed before a recipient accepts a delivery. No payment, private data or customer acceptance formed part of this check.
