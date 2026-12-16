# Council of AI decision rehearsal candidate

A working local integration (v0.3.0) of a synthetic globe, deterministic scenario queue,
scripted agent-role messaging, canonical evidence export, replay and controlled
comparison. This is one package in the existing Council monorepo. It is a
rehearsal workbench, not the completed production estate or a live agent society.

## Start

Requires Python 3.10+ and a browser. The app itself needs no pip/npm install,
API key, container runtime or paid model. From the repository or extracted
source archive root:

```sh
python3 packages/world-rehearsal/main.py serve
```

Open **http://127.0.0.1:8765**. Ctrl-C stops the process and removes its temporary
SwarmChat message store. Exported bundles remain wherever you save them.
The host binds only IPv4 loopback; do not expose this developer server publicly.
There is no production identity, tenant isolation or durable human approval here.

## From a selected finding to a reviewable report

1. Load **one canonical evidence-event JSON file**, between 1 byte and 64 KiB.
   The file must be UTF-8 and contain an exact `csoai.evidence-event/0.1` event ID.
   The host rejects duplicate keys, non-finite numbers, missing or altered identity,
   batches and oversized files. Source numbers must be within ±9,007,199,254,740,991
   so browser save/reopen cannot silently round copied metadata. This includes
   large integral floats that a browser would save as unsafe integers. This narrow
   workbench restriction does not change the canonical event schema. It treats
   links and instructions as data.
2. Explicitly choose **Evidence revocation at decision time**. This chooses the
   existing supplier fixture as an analogy; it does not infer a causal mapping or
   identify real affected decisions from the source.
3. Set population, seed and timing in the existing experiment controls. **Run matched
   rehearsal** creates a baseline and an evidence-aware bundle with identical
   parameters, then uses the existing replay and comparison functions. Source
   content does not change the simulation rules or secretly select parameters.
4. Inspect the comparison, selection-update denominator, source binding, SME,
   reviewer and AI-provider perspectives, and prospective follow-up requirements.
   No revocation window, no permitted decisions and no difference stay explicit.
   The globe and aggregate table show the evidence-aware branch of the pair.
5. Save the report, clear it and reopen it. The complete report must replay before
   it renders. Changing an input, loading another file or encountering an error
   clears the old result; a late response cannot replace a newer context.
6. Export the canonical report event if needed. It is unsigned, `UNMEASURED`, has
   a null value, and binds the source event ID and exact original file digest.
   Keep the full report and the exact source package for replay.

The report retains **the complete original source bytes** as base64, their SHA-256,
byte count and canonical event ID. Whitespace or a changed signature can change
the file digest while leaving the canonical ID unchanged because that ID excludes
signatures and anchors. Neither check verifies source truth or authenticates an
attestation. Source observation labels and timestamps remain in the original
bytes; the workbench invents no real observation time. Missing declared/observed
fields are shown as unavailable. Review saved reports before sharing them: source
retention, republication and model-training rights are not established by loading
a file. Canonical report export contains hashes and fixture results, not the raw
source file or source claim.

The local report wrapper is `csoai.finding-rehearsal-report/0.1`; its event remains
the existing canonical event schema. This adds no case store, scheduler, authority
service or second backend. `REPORT_REPLAY_MATCH` checks the whole source binding,
both runs, comparison, review text and scope flags. Recomputing a local report hash
alone cannot make an edited result replay. An entirely new, internally consistent
report is still possible: retain a trusted original digest when identity matters.

For repeat source observations, keep using the existing monorepo
`packages/evidence-fabric/research_cycle.py`, `research_cycle_view.py` and
`maintain.py` paths. They retain scoped repository comparisons and public-surface
rereads, with history and local exports. For a measured learning review, use the existing
`packages/evidence-fabric/render/learning_review_report.py` and its
`render/LEARNING-REVIEW.md` input contract: a validated evaluation card plus the
specific evaluation-review/learning-assessment metadata. This synthetic finding
report does not satisfy those receiver contracts automatically. These are joins
to existing workflows, not dependencies added to this archive, and this package
creates no periodic store, new scorer or model-training workflow.

Both report creation and the existing reader enforce a 2 MiB complete-report bound,
with refusal rather than truncation. The measured 64 KiB selected file / 10,000
record / 50 tick case produces a 404,964-byte pretty-printed report. The bound is
also checked for each report, including unusually shaped source fields and the
CLI's final newline. A 65,535-byte source filled with non-ASCII content in the
copied subject, method, claim and limits produces a 598,950-byte ASCII-escaped
pretty report with the same maximum pair. The original Unicode bytes and numeric
`1.0`/`-0.0` source forms survive actual browser save, reopen and event export;
comparison uses canonical content, while the original file remains byte-exact.

### Short FAQ

**What real decision should change?** The report deliberately leaves that question
open. A person must identify the actual affected decision, owner and evidence
dependency and explain whether the chosen recipe is relevant. A synthetic
selection difference supplies no authority or operational recommendation.

**How can a later observation test the hypothesis?** Before acting, declare the
real comparison, metric, denominator, time window, negative control and a result
that would contradict the hypothesis. Obtain any required real authority through
the existing authority/effect path. Retain a separate actual observation, its
limits and an independent readback; reference this report ID and source digest.
Compare it with that expectation. Missing exposure and contradiction are valid
outcomes. This checklist neither schedules the test nor counts it as completed.

**Can the report train or evaluate a model?** It calls no model, evaluates no model
and establishes no reuse permission. A provider must establish rights and define
a separate model/version/task-specific evaluation before making such claims.

## Complete local journey

1. Choose **Keep the initial evidence snapshot**, population 1,000, seed 42. Run.
2. Explore the sampled globe, rotate it, inspect a record and move the timeline.
   The accessible table contains the full aggregate timeline.
3. Inspect three scripted machine-role records actually stored/read through the
   vendored SwarmChat Store/API. Save the evidence bundle.
4. Choose **Check evidence at decision time** with the same population and seed.
   Run and save its bundle.
5. Clear the view and reopen the saved original. Replay must match before its
   contents render. Edited data is refused; an old result is cleared immediately.
6. Select both saved files and compare. Only the intervention may differ.
   Change an input and the previous verdict ceases to apply.
7. Use **Timing and simulation permit** to test expiry before any update, expiry
   before revocation, and revocation outside the timeline. These cases explicitly
   report missing exposure rather than presenting zero new selections as success.
8. Export canonical JSONL events. The original bundle is replayed before export;
   keep it alongside the events because JSONL alone cannot reproduce the run.

Supplier A's evidence becomes revoked at logical tick 3. The baseline deliberately
keeps its initial snapshot; the other intervention checks current evidence.
The resulting difference follows declared fixture rules. It is not evidence of
real-world procurement effectiveness, human behavior or regulatory compliance.
The result table separates retained state from new permitted updates. If expiry
blocks an update, the earlier selection may remain displayed; it is not a new
decision. Comparison includes every tick, the update denominator and a named
assessment when revocation or decision exposure was absent. Counts are
record-tick updates, not unique people or accepted real executions.

## What was consolidated

| Component | Implementation | Boundary |
|---|---|---|
| Event queue | Actual MIT `Event`/`Tempo` code extracted from the pinned earth-scale notebook | No original-author code claim; no large population/model benchmark |
| Agent communication | Seven actual MIT SwarmChat library modules, unchanged | Explicit temporary Store; private in-process send/read adapter; no upstream HTTP server |
| Globe and learning | New small UI using the existing globe projection convention; timeline, sample inspector, trace and practice lesson | At most 120 illustrative records, not real people; not an academy enrollment or credential |
| Evidence | Existing `packages/evidence-fabric/event.py`, unchanged; replay-checked canonical JSONL export | `csoai.evidence-event/0.1`, unsigned, `UNMEASURED`, null value; no new case/decision store |
| Selected finding | Exact-byte source binding, explicit recipe, matched pair and replayable review report | Source truth/signature, real decision mapping and training/reuse permission remain unestablished |
| Runtime probe | New opt-in Docker Engine API `GET /version` adapter | No Kiri source/binary copied; not connected by the app; real Kiri untested |
| Council OS integration | Portable candidate surface and existing public navigation links | No production dashboard tab, backend route, platform plugin or deployment added |

See [UPSTREAMS.json](UPSTREAMS.json) for hashes, exact commits and exclusions,
and [NOTICE](NOTICE) for attribution. GHOST code/assets, WVS survey data, model
weights, Cosign software and unverified research code are excluded.

## Evidence semantics

`REPLAY_MATCH` means that the complete unsigned bundle matches a deterministic
rerun using the exact local engine bytes. It is **not a verified signature**,
issuer authentication, an authenticated human decision, a witnessed external
effect, GSPC admission or certification. An unkeyed digest is not a signature.
Someone can produce another internally consistent synthetic scenario; replay
alone cannot establish who ran it or whether an asserted real event occurred.

The envelope `csoai.rehearsal-bundle/0.1` transports the existing canonical event.
Engine and vendor Python bytes plus the canonical event implementation are
fingerprinted. A changed implementation refuses old bundles; keep the exact
source archive for replay. Wall-clock timing and temporary chat identifiers
are deliberately outside the deterministic bundle.
If on-disk engine/dependency bytes change while the local host is running,
evidence creation and replay refuse until it is restarted. Cached modules must
not claim a newer implementation merely because its files replaced the old ones.
Version 0.2.0 added decision-exposure accounting. Version 0.3.0 adds the selected
finding/report journey and stricter non-finite JSON decoding; it leaves the
simulation algorithm and canonical event implementation unchanged. Version 0.1.0
and 0.2.0 bundles require their retained source versions and exact fingerprints;
they are not silently migrated or re-labelled. The pre-change package is retained
in Council commit `aed56a0c64300f689d41d894813a201fc3b0d167`.
Reopening a current bundle restores its own scenario settings in the form.

The logical `SimulationPermit` permits only `advance-simulation`, binds one
scenario, rejects expired/revoked/scope-mismatched/replayed ticks, and affects
only in-memory fixture state. It is not the estate's human authority gate.

Population is bounded to 1–10,000 records and 1–50 logical ticks. Active model
agents, model calls, learned surrogate updates and human participants are zero.
Lookup updates are counted separately. No billion-agent scale claim is made.

## CLI and tests

```sh
python3 packages/world-rehearsal/main.py run --population 1000 --intervention evidence-aware > bundle.json
python3 packages/world-rehearsal/main.py verify bundle.json
python3 packages/world-rehearsal/main.py run --intervention baseline > first.json
python3 packages/world-rehearsal/main.py compare first.json bundle.json
python3 packages/world-rehearsal/main.py events bundle.json > events.jsonl
python3 packages/evidence-fabric/event.py validate events.jsonl
python3 packages/world-rehearsal/main.py rehearse-finding selected-event.json --recipe evidence-revocation-at-decision --population 6 > finding-report.json
python3 packages/world-rehearsal/main.py verify-report finding-report.json
python3 packages/world-rehearsal/main.py report-events finding-report.json > report-event.jsonl
python3 packages/evidence-fabric/event.py validate report-event.jsonl
python3 packages/world-rehearsal/scripts/check_upstreams.py
python3 -B -m unittest discover -s packages/world-rehearsal/tests -p 'test_*.py'
python3 packages/world-rehearsal/scripts/smoke_candidate.py
```

The final command validates canonical event structure and identity, not producer
authentication, human authority or original-bundle replay. Export is local; it
does not submit to Council OS, the SAFE reader, a working group or a public board.
The CLI accepts bounded regular files and refuses nonregular or oversized input.
The smoke command builds this checkout's own archive, extracts it, checks source
hashes, runs the Python tests and CLI journeys, and requires a byte-identical
rebuild. It is not a tool for executing unknown uploaded source archives.
Timing can also be selected with `--rounds`, `--revocation-tick` and
`--permit-expires-tick` on `run` and `rehearse-finding`. The finding command requires
`--recipe`; no automatic recipe or intervention is inferred from source contents.

Optional, explicit, read-only runtime metadata request on a separately installed
Docker Engine compatible runtime (does not launch a container):

```sh
python3 packages/world-rehearsal/main.py runtime-status --socket /absolute/path/to/engine.sock
```

UI qualification uses separate development dependencies, not app dependencies:

```sh
npm install --prefix /tmp/council-rehearsal-tests --ignore-scripts --no-audit --no-fund jsdom@26.1.0 @playwright/test@1.57.0
NODE_PATH=/tmp/council-rehearsal-tests/node_modules node packages/world-rehearsal/tests/journey.cjs
NODE_PATH=/tmp/council-rehearsal-tests/node_modules node packages/world-rehearsal/tests/browser.cjs
```

Install Playwright Chromium for the last command if needed, or supply an installed
Chromium with `REHEARSAL_CHROMIUM_PATH`. The DOM journey uses real loopback HTTP
and exported bytes but stubs canvas and native downloading. It cannot validate
visual layout, native browser download behavior or accessibility conformance.
The separate browser test must pass in a browser-capable environment before UI
release. The runtime probe test is a protocol fixture, not a real Kiri test.

## Production integration still required

Version 0.3.0 local validation on 15 December 2026: 49 Python tests, 27 DOM/HTTP
journeys and 29 native Chromium checks pass, including actual report downloads,
source restoration, edited-input refusal, race guards and a populated 390px view.
The dependency-complete archive is qualified separately by the smoke command.
These are local receipts, not a new CI or deployment claim. Version 0.2.0 validation
on 8 November 2026 retained 34 Python tests, the 17-step
DOM/HTTP journey and 17 native Chromium checks. That CI also qualified fresh
archive extraction, the canonical consumer and a byte-identical rebuild.
[CI receipt](https://github.com/CSOAI-ORG/councilof-ai/actions/runs/42446519042).
See `QUALIFICATION.json` for exact scope and tested source.
This does not establish visual design perfection or accessibility conformance.
See [INTEGRATION.md](INTEGRATION.md) for the scoped connection and readiness map.

Use the existing Council OS route/pane and evidence handoff, not a second portal
or parallel authority store. Serve the surface and its API under one controlled
origin; the loopback server's CSP intentionally prevents cross-origin embedding.
Before public embedding, implement production authentication, request limits,
persistence/retention and the existing authority/effect profile. Preserve the
distinction between synthetic observations and independently accepted evidence.

The next proof remains one authenticated human approving one exact harmless
action, with executor scope/expiry/revocation checks, an independent observer
and a reproducible receipt. This fixture does not claim that proof. Live models,
learned-surrogate validation, academy workflows, daily index automation and
platform adapters need their own tested integration; links and scripted roles
do not establish that they are connected.

To create the dependency-complete source archive, use:

```sh
python3 packages/world-rehearsal/scripts/package_candidate.py --output /tmp/council-rehearsal-candidate.zip
```
