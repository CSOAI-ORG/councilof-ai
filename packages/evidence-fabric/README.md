# evidence-fabric: one evidence event, five carriers

Code Apache-2.0. The `csoai.evidence-event/0.1` schema and the field mappings below are CC0-1.0.

`csoai.evidence-event/0.1` is one observation taken from a record that already exists. It says what was
declared, what was observed, which state that leaves, and the limits of the read. It is evidence, not a
verdict. The renderers only change its shape. None of them mints a measurement.

```sh
python3 event.py validate EVENTS.jsonl
python3 render/ocsf.py    EVENTS.jsonl > findings.ocsf.jsonl     # OCSF 1.9.0 Detection Finding (2004)
python3 render/otel.py    EVENTS.jsonl > evaluation.otlp.json    # OTel event gen_ai.evaluation.result
python3 render/sarif.py   EVENTS.jsonl > evidence.sarif          # SARIF 2.1.0
python3 render/intoto.py  EVENTS.jsonl > statements.jsonl        # in-toto Statement v1
python3 render/ecs_hec.py EVENTS.jsonl > hec.ndjson              # ECS document in HEC NDJSON
python3 render/oasf_eval.py EVENTS.jsonl --events-url URL > eval.json # OASF 1.1.0 core/evaluation module (id 102)
python3 ingest/sarif_in.py REPORT.sarif --read-at <UTC> > events.jsonl    # third-party SARIF, declared side
python3 event.py payload <member> EVENTS.jsonl --as-of <UTC> > batch.json # unsigned batch record to sign
python3 verify.py batch.json batch.signed.json EVENTS.jsonl --did did.json --tamper-control
python3 -m pytest -q .                                            # tests (needs pytest, jsonschema, pyyaml, cryptography)
```

## Rules the code enforces

The tests show that each of these rules can reject an event.

- `state` has six values: CONSISTENT, DIVERGENT, PARTIAL, UNMEASURED, UNCHECKABLE and NOT_DISCRIMINATING. There is no pass state and no grade.
- **UNMEASURED and UNCHECKABLE never carry a number.** `value` must be `null`, and every renderer refuses the event otherwise (`tests/test_doctrine.py`).
  - This test was written first and failed first. With the renderer guard absent (lane commit `8abff609f`), 20 of its cases failed. They pass once the guard is added.
- `value` is set only when a number was actually measured. It is never an estimate.
- A CONSISTENT event must carry a negative control that was actually run. A control that came back other than expected is refused.
- `limits[]` must hold at least one entry.
- `event_id` = `sha256:` + sha256 of the RFC 8785 (JCS) bytes of the event, leaving out `event_id`, `signature` and `anchors`.
  - Signature and anchors are attestations *about* the event and are added afterwards, so an OTS upgrade does not change the id.
  - A correction is a new event whose `supersedes` names the previous id. The old event is never edited.

## Mapping

| Field | OCSF 1.9.0 Detection Finding (2004; never 2003 Compliance Finding) | OTel `gen_ai.evaluation.result` (Development) | SARIF 2.1.0 result | in-toto Statement v1 | ECS (HEC) |
|---|---|---|---|---|---|
| event_id | `finding_info.uid`, `metadata.uid` | `csoai.event_id` | `fingerprints["csoai/event_id/v1"]`, `guid` (derived) | `subject[0]` digest | `event.id`, `related.hash` |
| subject.locator | `resources[].uid` | `csoai.subject.locator` | `artifactLocation.uri` | `predicate.subject` | `url.full` |
| claim.text | `finding_info.desc` | `gen_ai.evaluation.explanation` | `message.text` | `predicate.claim` | `message` |
| method | `finding_info.analytic` | `gen_ai.evaluation.name` | `ruleId`, `tool.driver` | `predicate.method` | `rule.*` |
| state | `status_id`: CONSISTENT 4, DIVERGENT 1, else 99 + `status_detail` | `gen_ai.evaluation.score.label` | `kind`: pass / fail / open / review / notApplicable | `predicate.state` | `event.outcome`: success / failure / unknown |
| value | `unmapped.csoai.value`, **only if measured** | `gen_ai.evaluation.score.value`, **absent unless measured** | `properties.value`, **absent unless measured** | `predicate.value` (null) | `csoai.value`, **only if measured** |
| declared / observed | `evidences[].data` (two items) | `csoai.declared_sha256`, `csoai.observed_sha256` | `properties.*_sha256` | `predicate.declared/observed` | `csoai.*_sha256` |
| negative control, limits, signature, anchors | `unmapped.csoai.*` | `csoai.*` | `properties.*` | `predicate.*` | `csoai.*` |

Carrier choices, with the reason for each:

- **Severity.** OCSF `severity_id` is always 1 (Informational), because we do not rate risk.
- **OCSF value field.**
  - OCSF has no field for a measured value.
  - `confidence_score` is the event source's confidence and `risk_score` is a risk rating. Neither of them is our measurement, so the value goes under `unmapped`.
  - This departs from the 30 Sep plan, which put the value in `confidence_score`.
- **SARIF level and guid.**
  - `level` is `"none"` whenever `kind` is not `fail`, as SARIF requires.
  - `guid` is the first 16 bytes of `event_id` laid out as a UUID. The full id is in `fingerprints`.
- **in-toto predicate type.**
  - The predicate type is `https://councilof.ai/spec/evidence-event/v0.1`, not `eval-result/v0.1`. That draft (in-toto/attestation PR #575, open, head `0c70fc3c`, read 30 Sep 2026) requires three things:
    - `claims[].passed`, which is a threshold verdict
    - `sampleSize`
    - exactly one model identity and one dataset identity
  - A declared-vs-observed record has none of these, and filling them in would invent a pass mark.
  - `assuranceLevel` is still set: `third_party` for our own method, `reproduced` for a re-run of someone else's method.
  - The DSSE envelope is emitted **unsigned**. `/api/board-sign` signs canonical JSON, not DSSE PAE bytes. The batch signature (below) covers the events.
- **ECS mapping.**
  - `event.category` is `["configuration"]`, never `intrusion_detection`.
  - `event.outcome` for UNMEASURED is `unknown`, never `success`.
  - `event.risk_score` is never emitted.
- **Live ingestion is UNMEASURED.** No SIEM, collector or tenant ingestion was run. Each golden output is checked only against the carrier's published schema or registry.

## Validators

Each validator is pinned under `vendor/`, and the tests read it offline.

| File | Source | sha256 |
|---|---|---|
| `ocsf-1.9.0-detection_finding.schema.json` | `https://schema.ocsf.io/schema/1.9.0/classes/detection_finding?profiles=` (read 30 Sep 2026) | b680763405d2e472cb3c3c52bd6ca9f5555f048445e8f6092c5cfdd53ae63161 |
| `sarif-schema-2.1.0.json` | oasis-tcs/sarif-spec@adbb670c `sarif-2.1/schema/sarif-schema-2.1.0.json` | c3b4bb2d6093897483348925aaa73af03b3e3f4bd4ca38cef26dcb4212a2682e |
| `oasf-1.1.0-module-evaluation.schema.json` | `https://schema.oasf.outshift.com/schema/1.1.0/modules/evaluation` (read 30 Sep 2026) | d1035648e15743cab5454eac11739a4bdbe0deb135d33b9007515d023c5b045d |
| `otel-genai-events.yaml`, `otel-genai-registry.yaml` | open-telemetry/semantic-conventions-genai@bcc7f9c2 `model/gen-ai/` | 55de2362…, 62f9f9ac… |
| `ecs-subset.json` | the fields we emit, taken from elastic/ecs@9868ff5b `generated/ecs/ecs_flat.yml` (sha256 4277630b…) | — |
| in-toto | `in-toto-attestation` (PyPI) `Statement.validate()`; the test is skipped if it is not installed | — |

## Signing a batch

Events are signed as a batch, through the existing board-sign path:

1. `python3 event.py payload <member> events.jsonl --as-of <UTC> > batch.json`
2. On the host that holds the caller token: `sign_record.py batch.json --artifact-path <path> --extra extra.json`. This POSTs `/api/board-sign` and writes `batch.signed.json`, a `.ots` file and `.ots.json`.
3. `python3 verify.py batch.json batch.signed.json events.jsonl --did did.json --tamper-control` must print VALID. It must also report every one-byte tamper as INVALID.

A signature checked with a supplied DID document establishes consistency between these bytes, the signature and that supplied key. Independent issuer/key authentication is not established merely by `did.json`, and the signature does not prove that any claim inside is true.

## Bridges: probes, ingesters, maintenance

### EEE source observations and bounded arithmetic-review advice

`ingest/eee_source_in.py` reads two locally retained EEE manifests and their
sibling metadata through `packages/venturi-capsule/eee_checkpoint.py`. Each file
is read once with the existing compressed/expanded byte limits. Source identity,
declared revision, sorted unique paths, row counts and the body digest must agree.
Duplicate JSON keys, nonfinite values, final-path symlinks, nonregular inputs,
reversed observation times and contradictory inventories for the same immutable
revision are refused. A local integrity check does not authenticate a producer.

```sh
python3 packages/evidence-fabric/ingest/eee_source_in.py \
  --before RETAINED_BEFORE/manifest.jsonl.gz --after RETAINED_AFTER/manifest.jsonl.gz \
  --out NEW_LOCAL_OBSERVATION_DIRECTORY --delta-receipt NEW_LEGACY_DELTA.json
python3 -B -m unittest discover -s packages/evidence-fabric/tests -p 'test_eee_source_in.py' -v
```

The output is an existing `csoai.evidence-event/0.1` with `PARTIAL`, `value: null`
and no signature. The event keeps the recorded candidate observation time; an
import does not make an old source observation fresh. It preserves both manifest
digests, revisions and observation times. Complete file-pin counts compare OID,
declared size and LFS status. The optional legacy delta retains its original
OID-only meaning and serialization. Record paths, sidecars, other source files
and review candidates are separate units; none is a model-execution count.

Only the existing `eee_record.is_record` and `sidecar_path` convention connects
records to sidecars. A changed/added record or changed sidecar yields one
deduplicated arithmetic-review candidate for its exact owner. A removed record
requires removal review. Orphan sidecars, unknown file kinds and a retained
sidecar whose owner disappeared remain `MAPPING_HOLD`. There are no inferred
external claim identities, model identities, review recipients or permissions.
The full upstream record and sidecar contents are not fetched or evaluated.

Details use hashed path references and fixed OID/size/LFS projections. The default
limit is 100 detail rows; `--detail-limit` accepts 0 through 500. Complete action
counts, retained/omitted counts and a digest over **all** affected metadata remain
present even with zero retained details. The digest uses JCS objects ordered by
their emitted target reference, each followed by one LF. Hashing minimizes
displayed source text; it does not anonymize publicly guessable paths.

The CLI exclusively creates `events.jsonl`, an event-derived `summary.md`, OTel
and OCSF renderings, and `validation.json` containing their byte digests. It checks
the current event schema, the vendored OCSF Detection Finding schema and required
GenAI names/wire types from the vendored OTel Development semantic registry. The
OTel check is a registry subset, not full OTLP validation or live receiver uptake.
Runtime packaging uses the workflow's pinned `jsonschema` and `PyYAML` dependencies.
Invalid inputs produce a bounded refusal before output; partial local writes on
retention failure are preserved, never silently overwritten.

The existing six-hour `eee-freeze-fluid` FLUID step retains this packet in its
diagnostic artifact, outside the existing `today/` publication and `batch/`
signing inputs. The unchanged `eee_record` capsule producer still has its
separately identified sidecar-only capsule gap under
[#5268](https://github.com/CSOAI-ORG/councilof-ai/pull/5268). This bridge exposes
impact advice without claiming that correction was released, recomputing a
score, renewing claim validity, dispatching a model, updating the signed claim
feed, granting source permission or admitting a public GSPC result.

### Canonical OpenShift CPU handoff under quotation HOLD

`ingest/openshift_canonical_in.py` is an offline repository CLI for three
explicitly pinned full-237 CPU producer versions. It reads the original
`csoai.gspc-run-bench-result/0.1`, persisted runtime, export envelope, exact
before/after receipt-chain bytes, retained source directory, qualification and
the pinned board snapshot. The final chain entry is the receipt; no replacement
receipt is minted. Actual inputs and output events remain private.

```sh
python3 ingest/openshift_canonical_in.py RESULT.json \
  --runtime RUNTIME.json --export EXPORT.json \
  --chain-before BEFORE.jsonl --chain-after AFTER.jsonl \
  --qualification QUALIFICATION.json --board RETAINED_BOARD.json \
  --source-dir RETAINED_SOURCE_DIR --read-at ACTUAL_READ_TIME_UTC > events.jsonl
python3 event.py validate events.jsonl
python3 render/otel.py events.jsonl > otel.json
python3 render/ocsf.py events.jsonl > ocsf.json
python3 -B -m unittest discover -s tests -p 'test_openshift_canonical_in.py' -v
```

The initial producer requires its retrospective qualification record, including
an exact digest/size/full-bank binding to this result. The two later producers require
the pinned inline HOLD policy to match both runtime and receipt. No input
can upgrade `C-2026-1120-02`, `HOLD`, runtime-validation-only or
`HARNESS_UNAVAILABLE`. Changed bank/model/source identities, modified history,
resealed qualification upgrades and extra metadata fields are refused. The
reader verifies each supplied receipt link and the final result/runtime files;
it does not claim to have read historical result files that were not supplied.

The already-public canonical mill source is checked against a code-owned digest
before its exact `load_bank`, `axis_prompt` and `read_label` functions are loaded
and called on retained bytes. The module's main function is never invoked. This
rechecks the 237 item identities and labels without model inference, another
grader, network access or a mill admission attempt. There is no caller flag to
replace supported pins. Source changes require review of this importer.

The existing event builder emits `PARTIAL`, `value: null`, no signature, and
review-needed metadata. It keeps the genuine `openshift-cpu-loopback` route and
unknown safeguard profile. The two original profiles retain
`per_item_elapsed_ms: null`. The additional timing profile requires the reviewed
runner, exact `--record-item-timing` arguments, method metadata and 237 integer
client-call durations plus returned/error outcomes. These durations include
request construction, endpoint I/O and response decoding; they exclude prompt
construction, between-call sleep, grading and service startup. They are
producer-recorded client timings, not server compute time or independent timing
attestation. Malformed durations, a total beyond the pinned 225-second runner
budget, changed method scope and retrospective timing additions are refused.
An empty returned answer stays distinct from a handled request error; both can
remain unparsed. Counts are explicitly a canonical label recount under HOLD,
never a ranked board score. Original raw
results remain unchanged. Prompt/answer text, stderr, arguments, local input
paths and free-text metadata are not projected. Digests establish retained
consistency, not authenticated execution, independent reproduction, receiver
acceptance or public release authority.

Importer version 0.2.0 derives a new event identity from its reviewed method
bytes. Existing events and original results remain unchanged; it does not
backfill timing or reuse an older event identity for a new derivation.

Runtime dependencies are Python's standard library, this importer, existing
`event.py`, and the already-retained pinned source/bank inputs. JSON Schema is
used by tests only; the optional OTel/OCSF renderers are already present. The CLI
prints one event only after all checks succeed; refusal exits 2 with a bounded
error code. A future private postprocessor must retain inference/receipt success
independently of event-emission failure, preserve the original export and chain
bytes, and use exclusive event-file creation. This change itself does not
configure that postprocessor, alter a cluster schedule, admit a public GSPC card,
invoke Layer 0 or publish any result.

### Native OpenShift governance handoff

`ingest/openshift_native_in.py` reads the retained
`csoai.gspc-governance-real-candidate/0.1` format. It is a repository CLI;
this addition does not publish a package or configure a cluster job.

```sh
python3 ingest/openshift_native_in.py NATIVE_RESULT.json \
  --export NATIVE_EXPORT.json --receipt NATIVE_RECEIPT.json \
  --chain-before RECEIPTS_BEFORE.jsonl --chain-after RECEIPTS_AFTER.jsonl \
  --source-dir RETAINED_SOURCE_DIR --read-at ACTUAL_READ_TIME_UTC > events.jsonl
python3 event.py validate events.jsonl
python3 -m unittest discover -s tests -p 'test_openshift_native_in.py' -v
```

The reader requires exact before/after chain bytes, the export envelope, the
receipt copy and the task, scoring, runner and launcher sources. It verifies
their supported pins, exact result digest, all receipt digests and links, one
append, and each of the 24 native prompt/expected-label/anchor identities.
Hashes declared by a replacement source do not override the adapter's pins.
A changed runner or task requires a reviewed adapter update. Supplied Python
sources are parsed as literals, never imported or executed.

The native labels and summaries stay explicitly native. The output uses the
existing evidence-event builder with `PARTIAL`, `value: null`,
`canonical_prompt_parity: false`, no signature and review-needed metadata.
It recounts stored labels; it does not regrade outputs, fabricate an Inspect
log, admit a board card or treat the scoring-source digest as scorer execution.
An accepted chain establishes consistency of supplied artifacts, not trusted
capture, inference authenticity, an independent receiver or release authority.
No prompt or raw response text is copied into the event. Validation failures
exit 2 before any event is emitted. The committed controls are synthetic;
actual private results and operational receipts stay outside this repository.

### Added handoffs (29 October 2026)

`ingest/cisco_mcp_in.py` imports a retained Cisco MCP Scanner `--format raw` envelope.
It is distinct from `ingest/sarif_in.py`: the scanner's documented envelope is JSON,
not SARIF, and `--raw` produces a different shape. Supply the scanner version and the
time the report was read; the envelope does not authenticate either.

```sh
python3 ingest/cisco_mcp_in.py REPORT.json --read-at 2026-10-29T00:00:00Z --scanner-version ACTUAL_RECORDED_VERSION > events.jsonl
python3 -m pytest -q tests/test_cisco_mcp_in.py tests/test_openshell_otel.py
```

Every imported result stays UNMEASURED with no number and no executed control.
The full per-item finding, requested analyzers and raw-report digest are retained.
`is_safe: true`, skipped/error statuses and empty results never grant permission or
become an independently measured result. Unknown envelope shapes and malformed rows
are rejected before output. Tests use synthetic wire fixtures; no Cisco scanner or
remote server was run, and no vendor review is implied. Source contract:
[output-formats.md at 21a87b4b](https://github.com/cisco-ai-defense/mcp-scanner/blob/21a87b4bc818c2e279d9af6cf5b20ed386dfc9b5/docs/output-formats.md).

`render/openshell_otel.py` adds the input-policy and source-report digests to a new
OpenShell-specific OTLP export. It reuses the existing renderer without changing its
hash-pinned bytes or frozen outputs. See the
[retained capture and optional export](examples/openshell-otel/README.md).
The input-policy digest is not an assertion about effective installed policy.

The [integration reconciliation](../../docs/standards/osaia-safe-reverification/INTEGRATION-RECONCILIATION-20261029.md)
maps these handoffs to existing adapters, approval records and remaining runtime checks.

| Path | What |
|---|---|
| `probe/release_parity.py` | Compares the latest version on the package registry (PyPI or npm) with the repository's latest release tag. |
| `probe/licence_parity.py` | Compares the licence the registry declares with the SPDX licence GitHub detects. NOASSERTION is reported as UNCHECKABLE. |
| `probe/quote_reread.py` | Re-reads a quoted claim at its URL and checks whether the quote is still there. This is the basic step of claim maintenance. |
| `probe/a2a_card.py` | Checks an A2A agent card at its well-known URI. It uses `scripts/census/a2a-card-probe.py`, with a control path on the same host. |
| `probe/mcp_registry.py` | Compares the MCP Registry's latest entry with the package registry or the image tags. When a remote endpoint is listed, it runs `scripts/census/mcp-remote-probe.py` against it. When no remote is listed, the result is UNMEASURED. |
| `probe/mcp_stdio_tools.py` | Compares a README's claim about which tools a server exposes with what the server's `tools/list` returns. It runs locally over stdio with no credentials. |
| `ingest/garak_in.py` | Reads a garak report and recounts it. garak holds the method; we hold the run and the recount. |
| `ingest/openshell_in.py`, `../../harness/openshell-adapter/ocsf_out.py` | Turns declared-vs-observed rows from the OpenShell adapter into events, and renders them as OCSF output. |
| `ingest/safe_in.py`, `safe_pack.py`, `safe_pack_verify.py` | Turns SAFE re-verification records into events, and builds the frozen pack from them. |
| `oasf/build_record.py` | Builds our OASF 1.1.0 record with a `core/evaluation` module. It is a sibling of the AGNTCY lane draft, which it does not edit. |
| `batch.py`, `anchor.py`, `verify.py` | Assemble a batch, log it in Rekor and upgrade its OTS proofs, and verify it offline. |
| `maintain.py`, `ops/maintain-cron.sh` | Plan, detect and run the day-7, day-30 and day-90 re-reads of each signed batch, then sign, anchor and store each one privately. |

All probes send read-only GET requests, or `initialize` plus `tools/list`. They send no credentials and never call a tool. Anything that needs an account is reported as UNMEASURED, with the reason.

### Inspect interrupted maintenance before retrying

Use the existing maintenance tool to inspect a retained evidence root:

```sh
python3 packages/evidence-fabric/maintain.py pending /path/to/evidence-root --today YYYY-MM-DD
```

This command is read-only. It lists due checks, local checkpoint errors, interrupted
staging directories and downstream reconciliation work. A local checkpoint is complete
only when its parent/check/date binding, saved target copies, event identities, digest,
byte count, event count and state counts match the canonical `event.py` validation and
all retained probe outputs. File existence alone does not complete a check.

`due` and `pending` include checks scheduled through the end of `--today` for planning.
`run` waits for the actual UTC timestamp: a fresh check scheduled later returns
`NOT_YET_DUE` with no output or staging directory and can run once that instant arrives.
Existing interrupted output remains visible for review even before its scheduled time.

New `run` output is assembled in a temporary sibling directory. The complete
`maintenance_of` metadata is written before that directory is published under its
scheduled name. A process lock prevents overlapping maintenance workers. A failed or
interrupted attempt retains its staging output. An existing partial, malformed or
signed output is never overwritten by an automatic reread; `run` returns a review
state without an `out` directory for the cron's signing loop.
This provides atomic visibility across process interruptions; it is not a claim of
whole-directory durability after storage or power failure.

For an interrupted attempt, inspect the reported checkpoint errors and retained
staging bytes. Reconcile the parent, schedule and complete probe output before
authorizing recovery. If a staged checkpoint is complete, preserve and reconcile that
same output instead of silently replacing it with new observations. A change in the
parent or target input requires a separately reviewed maintenance plan.

After local completion, `pending` still reports downstream reconciliation. The existing
`ops/maintain-cron.sh` signs only directories returned by its current `run` invocation;
it now records a bounded `pending --summary` readback even when the reread fails, and
logs non-producing run states instead of calling them "nothing due". It does not
retain an artefact-bound upload receipt. `batch.signed.json`, anchor files
and `verify.json` are reported as present but unverified. Their presence does not prove
current signature validity, successful upload or recipient acceptance. Check the
existing signer, verifier and private destination records for the exact batch before
retrying any external effect. Local absence can also follow a successful external
operation whose return was lost. This inventory does not sign, anchor, upload, send,
or automatically repeat those operations.

Focused offline regression check:

```sh
python3 -m unittest discover -s packages/evidence-fabric/tests -p test_maintain.py
```

### W3C Agent Conformance Reporting Format v0.1 (`render/w3c_acr01.py`)

Re-expresses events, GSPC board axes and signed-card states in the v0.1 per-check record of the W3C Agent Conformance and Benchmarking Community Group (text of 30 September 2026, list message [0087](https://lists.w3.org/Archives/Public/public-agent-conformance/2026Sep/0087.html); a Community Group text, not a W3C Standard). JSON key names are ours; v0.1 fixes fields and values, not a wire format.

```sh
python3 render/w3c_acr01.py EVENTS.jsonl --causes CAUSES.json > report.json
python3 render/w3c_acr01.py --validate report.json      # rows 1-14, run level, 5.4; exit 1 on any rejection
```

| event state | v0.1 state | cause |
|---|---|---|
| CONSISTENT | pass | none |
| DIVERGENT | fail | none |
| PARTIAL | inconclusive | declared by the producer (sidecar), else `unavailable`, labelled as a default |
| UNCHECKABLE | inconclusive | declared, else `unavailable` |
| UNMEASURED | not-exercised | declared, else `unavailable` |
| NOT_DISCRIMINATING | void | `evidence-does-not-hold` |

UNMEASURED and UNCHECKABLE never become pass or fail, on events, axes or cards. `other-verdict` and `discrimination` stay `unknown` (or `possible-not-demonstrated`) unless the renderer ran both sides of a delta-related pair itself. Our `negative_control {expected, got}` is a declaration, not a pair. Section 5.4 is answered with shown-by-run, control, prior-run or nothing, never with silence. The golden `tests/golden/w3c_acr01.safe-signature.json` is a real control-run fail: the board signature over the SAFE pack's FREEZE.json passes on the signed bytes, and each of three altered-preimage controls returns fail with its own rule, under the same checker revision and configuration digest.

### OASF 1.1.0 evaluation module (`render/oasf_eval.py`)

The ADS face of the same events. Every event becomes a `datasets[]` pointer (`<events-url>#<event_id>`, with state,
subject, method, holder, declared/observed sha256, control, limits, signature, OTS as key-value metadata). Only a
measured number becomes an `evaluation_report.metrics[]` entry (`type` gauge, UCUM unit, value as a string data
point). UNMEASURED and UNCHECKABLE never become a metric or a value, and no `overall_rating` or `overall_scores`
is ever written (`tests/test_oasf_eval.py`; fail-first run recorded in `receipts/F-OASF.fail-first.txt`). The golden
validates against the official module and record schemas served by schema.oasf.outshift.com.

### Offline SAFE pack readback (7 October 2026)

For publication, contribution and artifact-date qualifications beside the historical RFC draft, see [SAFE re-verification current status — 7 October 2026](../../docs/standards/OSAIA-RFC-SAFE-evidence-reverification-profile-CURRENT-2026-10-07.md).

Use the repository source together with the reviewed `safe_freeze_v2.py` consumer beside it:

```sh
python3 packages/evidence-fabric/safe_pack_verify.py --offline --pack docs/standards/osaia-safe-evidence-pack
```

The external verifier reads the retained pack without replacing its stamped `verify.py` or other frozen bytes. The retained stamped `verify.py` can still print `VERIFIED`/exit 0 when signature material is absent. That historical byte/readback result establishes neither issuer authentication nor admission; use this external consumer for the corrected verdict contract. It checks sums, schema controls, derived events/renders and the freeze signature. A confirmed failed check returns `INVALID` (exit 1); unavailable files or dependencies return `UNCHECKABLE` (exit 2). When all checks hold under the supplied DID key, it returns `SELF_CONSISTENT_UNAUTHENTICATED_KEY` (exit 2), with `signature_valid: true` and `issuer_authenticated: null`. This consumer provides no independently authenticated issuer input and emits no `VERIFIED`/exit 0 result.

This source command requires the reviewed signature-consumer predecessor; it does not imply a published package release. PyPI 0.1.0 lacks `verify-safe-freeze`; the retained 0.1.1 candidate is not published. No production signing, OTS anchoring or admission is established by this readback. Future generated packs copy the same helper into `lib/` before freezing; historical packs remain immutable.

### Selected-pack code boundary (7 October 2026)

Use the reviewed repository reader with `--offline --pack PATH`. It treats the selected pack as data and never executes its `validate.py` or imports its `lib/`. Record validation accepts only the reviewed 0.1-draft schema bytes and runs reader-side schema, cross-record and negative controls. Derivation uses only hash-qualified implementations beside the external reader. An unsupported schema or unavailable qualified implementation is `UNCHECKABLE` (exit 2). A supplied-DID signature does not authorize execution of pack code.

Python's `-I` isolates interpreter imports; it is not an operating-system sandbox. The immutable historical verifier still contains its old executable-pack behavior. Do not run a verifier supplied by an unknown pack; invoke this external repository source instead. This source change does not authenticate an issuer or establish admission.

All selected-pack reads are confined to regular files inside its root. Absolute or parent paths, duplicate manifest entries, symlinks and special files are rejected before reading. Each file is read once through no-follow directory-relative opens; later checks consume the same approved bytes. The derivation worker receives those bytes through standard input and never opens selected-pack files or imports selected-pack libraries. Missing listed files remain `UNCHECKABLE`; an observed digest mismatch remains `INVALID`.

Run the external reader in an already trusted Python environment, for example:

```sh
python3 -I -B packages/evidence-fabric/safe_pack_verify.py --offline --pack /path/to/pack
```

The interpreter and installed dependencies belong to that trusted environment. The selected pack supplies data only; its signature does not establish trust in code or authorize execution.
