# Council of AI · MEOK companion

A native MCP Apps view over the **existing** Council tools and AG-UI event stream. The same generated HTML also runs as a standalone browser workspace. This is an interface and observation projection, not a replacement router, evidence ledger, charter or authority service.

## What is implemented

- A `ui://council/live-panel/2` resource with the standard `text/html;profile=mcp-app` MIME type, attached to existing `board_totals`, `get_axis`, `verify_card` and `server_evidence` tools. Tool names, arguments, handlers and count remain unchanged. `board_totals` advertises OpenAI thread and global sidebar entrypoints with the Council/MEOK title; opening it reads the public board, not a private conversation.
- Activity, Evidence, Benchmarks, Academy and Connections views. Explicit user questions go to the fixed public `/api/agui/run` endpoint. The existing `aguiTalk` stream/parser/reducer is reused. Per-request run/thread identity is checked; missing terminal events, changed identities and malformed streams are not presented as completed. No automatic retry, page-execution consent, paid-tool confirmation or payment is sent.
- The installed MCP Apps SDK provides the host bridge, user-requested follow-up explanation and file download. A connected host receives only the selected observation when the user asks for an explanation. No hidden reasoning, unrelated conversations, keystrokes, private platform Academy database or other host tools are read.
- A local correction draft bound to the observed thread, run and revision. The user stages it, then reviews and explicitly sends that text, task identity, observed question and a bounded result excerpt through the current host’s text-message bridge. The expanded preview shows the exact staged payload; excerpts over 2,000 characters are marked truncated and the source/status remain explicit. Editing, a new task or host lifecycle change invalidates the stage. Duplicate clicks cannot send twice; a refusal or unknown delivery never retries automatically. A late acknowledgement cannot mark a new task or host session delivered. This is a conversation handoff, not an authenticated private MEOK graph update or execution approval.
- Local-only imports for Inspect and lm-evaluation-harness JSON summaries. Model/task labels, versions, original metric values and sample counts remain separate. Imported values are labelled unverified. No benchmark runs, combined safety percentage or proof of training is invented.
- Local-only import of an unsigned EvalHub review evidence event. It preserves the selected job, run state, export state and exact artifact identities. A pending review download binds the exact imported file bytes and keeps execution on HOLD. It does not record a human decision or submit evidence to a receiver.
- Task-triggered learning suggestions over three **existing** Council Academy exercise IDs. Short practice is session-local and distinct from the Academy's reproduction-plus-negative-control completion rule. The exact published inventory can be checked on demand: changed bytes mean review due, not automatic policy adoption. Correct practice creates no certificate, XP entitlement, human identity or execution permission.
- A privacy-minimised **unsent local review note**: task state and tool labels only. It is not the canonical Watchdog daily index, evidence-event record, case store or authority receipt. Submission to Council, an AI vendor, a regulator or WG-SAFE remains a separate authorised human process.
- An opt-in standalone second window that receives only task status and tool names through a random, same-origin BroadcastChannel. It can be moved to an extended monitor/TV. It has no control authority, no prompt or reply content, and clears on revocation. Native smart-TV pairing, Cast, device control and background surveillance are not implemented or claimed.

## Build and reproduce

```sh
node scripts/build-council-native-panel.mjs
node scripts/build-council-native-panel.mjs --check
node scripts/test-council-native-panel.mjs
node scripts/test-council-panel-controls.mjs
node packages/council-panel/browser.test.cjs
node packages/council-panel/evaluation-evidence.browser.test.cjs
# One explicit public question against the deployed AG-UI service:
node packages/council-panel/live-check.cjs --live
```

The build uses the repository's existing esbuild. The self-contained MCP Apps SDK `2.0.4` is vendored from its npm distribution and SHA-256 checked before bundling. Its upstream license and package metadata are retained in `vendor/`. There are no runtime CDN scripts or new root dependency installs. The generated HTML and JSON resource are checked in; the mandatory producer check and protected production build check regeneration before deployment. No private credential, paid provider or model download is required for these tests.

Correction tests cover task/revision changes, duplicate dispatch, refusal, malformed acknowledgement and delayed replies after invalidation. Host controls are disabled without advertised text-message capability; teardown disables them and late initialization cannot reopen an obsolete connection.

The browser test uses the real bundled SDK with an **owned protocol host fixture**, not a signed-in ChatGPT/Claude account. SDK registration tests use the actual installed MCP server SDK. The explicit live test runs the real staged panel against the deployed Council read-only AG-UI path. These are different acceptance scopes.

## Platform connection and release

This change adds presentation metadata to the existing `/mcp` and `/mcp/free` doors, not another public MCP server. After the protected master/GitHub Actions release, a supporting host must refresh its connection and discover the UI resource. OpenAI's `thread` and `global` entrypoints and portable MCP Apps rendering are host-dependent. Global metadata requests sidebar presentation; it does not establish that a signed-in host installed or displayed this candidate. No vendor directory submission, native ChatGPT/Claude installation, accreditation or all-platform interception is established by source tests.

For a text-only client, existing tool results remain unchanged. In a UI host without follow-up messaging or downloads, the request fails visibly rather than claiming delivery. A native sandbox cannot use the local second-screen channel; the view directs the user to the standalone workspace.

The native panel at `/native-panel/` is public after deployment. Its fixed evidence queries do not attach any private MEOK runtime, user memory or agent credential. Connecting private Hives, bot accounts, ACP/agent providers and genuine human approvals needs authenticated adapters and end-to-end acceptance at the actual executor. No arbitrary agent URL or key is accepted in this first view.

## Evidence and authority boundaries

The displayed trace referee is deterministic stream validation, **not** a separate human, a model consensus, proven BFT or a new GSPC grade. A public board measurement is not the user's current task's safety score. Source labels are rendered as reported. Downloaded panel observations and practice notes are unsigned UI exports, not replacements for `csoai.evidence-event/0.1` or `csoai.hitl-authority-effect/0.1`.

Stopping observation closes the client read; it does not prove cancellation of a remote effect. Consequential actions, enrolment, spend, publication and repair retain their existing independent gates. The public tools' endpoint behavior and source freshness are observed on each explicit request; the panel does not assert continuous coverage.

Source-rights, applicability, jurisdiction, competent review and policy adoption remain separate. Indexed reference clauses are not an array of live legal controls. Existing Watchdog drafts and the operating controls were read; no case intake, public report submission, source scraping, legal text change or automatic regulatory determination was added. Council/OSAIA/Linux Foundation participation is not endorsement, and external course links are not access to provider-private training data.

## Local EvalHub evidence review

The input is the existing `csoai.evidence-event/0.1` contract, prepared by `scripts/pilot/evalhub-review-event.py`. This narrow exporter reuses the unchanged [gspc-harness PR24 appraisal](https://github.com/Council-of-AI-CSOAI-org/gspc-harness/pull/24) at commit `3d6a2519b172f36902aa9f0b64ce10796850f7cf`. It verifies the four receiver source-file digests before executing the local CLI against retained job-status, OCI manifest and card bytes. It retains source-file hashes and lengths; raw prompts, responses, model URLs and benchmark parameters are not copied into the event.

```sh
python3 scripts/pilot/evalhub-review-event.py \
  --receiver-dir ../gspc-harness/edge-receiver \
  --job-id SELECTED_JOB_ID_FROM_SUBMISSION \
  --job-status job-status.raw.json --manifest card-manifest.raw.json --card card-layer.raw.json \
  --observed-at OBSERVATION_TIME_WITH_TIMEZONE --out evaluation-review-event.json
```

The command writes a new file exclusively as RFC 8785 canonical JSON with a trailing newline and makes no network request. The importer accepts this exact canonical encoding, with optional surrounding JSON whitespace, and safe-integer counts only; duplicate keys, alternate numeric spellings and reformatted JSON are refused. Observation time is the local appraisal time, not a new model execution. A matched unsigned export produces `PARTIAL`, `value:null` and the producer's `REVIEW_ONLY` disposition. Failed or unavailable exports preserve their reported evaluation state and HOLD. Conflicts produce `DIVERGENT`; unavailable evidence produces `UNCHECKABLE`. These states describe the supplied export records, not model quality or a GSPC board grade.

Open the resulting file under **Evidence → Review exported evaluation evidence**. The browser checks the event's content identity and hashes the exact imported bytes, including whitespace. Those local checks do not authenticate the producer or repeat OCI verification. The UI labels the candidate unsigned and its claims unverified. Selecting another file or clearing the view invalidates the prior draft, including an import still being read.

The displayed download uses the existing `csoai.panel-review-draft/1` UI format. It records the imported-file SHA-256, event ID, source-file bindings and separate lifecycle states, with `HOLD`, `sent:false`, no execution authority and human review/receiver acceptance unestablished. It is not a canonical human decision. The existing H.I.M. challenge, authenticated decision and authority-to-effect owners retain those responsibilities; no principal, mandate, expiry, signature, reviewer acceptance or effect is invented here.

This is a presentation and local handoff extension. [PR26's detached receiver](https://github.com/Council-of-AI-CSOAI-org/gspc-harness/pull/26) remains the fixed historical checkpoint self-test; it does not accept this new event or establish live recipient acceptance. The separate [pinned runtime handoff study #5289](https://github.com/CSOAI-ORG/councilof-ai/pull/5289) and [source-reaction study #5261](https://github.com/CSOAI-ORG/councilof-ai/pull/5261) keep their existing scope and ownership. No receiver pin, signer, public route, case store, scheduler or automated lane is added. Other native model-run formats remain unsupported by this importer rather than being guessed into EvalHub.

Focused validation:

```sh
node --test packages/council-panel/evaluation-evidence.test.mjs
GSPC_EVALHUB_RECEIVER=../gspc-harness/edge-receiver \
  python3 -B -m unittest discover -s scripts/pilot -p test_evalhub_review_event.py -v
node packages/council-panel/evaluation-evidence.browser.test.cjs
```

The committed fixture is explicitly synthetic. The Python integration check runs the pinned upstream appraiser when `GSPC_EVALHUB_RECEIVER` is supplied; without that checkout it reports the integration case skipped. The browser check uses the generated bundled panel in an owned local server, blocks external requests, and verifies the actual downloaded draft, changed-file invalidation, incomplete/failed exports, authority refusals and late-read clearing. It establishes no signed-in host installation, model execution, genuine human review or external receiver acceptance.

## Official implementation references

- OpenAI plugin extensions: https://developers.openai.com/plugins/build/extensions
- MCP Apps: https://apps.extensions.modelcontextprotocol.io/api/documents/overview.html
- OpenAI MCP extension protocol: https://github.com/openai/mcp-extensions/blob/main/docs/spec.md
- Inspect evaluation log schema: https://inspect.aisi.org.uk/reference/inspect_ai.log.html
- Existing Academy source: `public/academy/exercises/exercises.json`, pinned in `academy.ts`.

## Next native acceptance

After protected deployment, open the thread entrypoint in a supported signed-in host, run a public evidence question, explain the selected result in that conversation, download it, import a benchmark locally and follow its Academy suggestion. Stage and explicitly send a correction, then repeat with a declined message, interrupted host connection, truncated stream and unavailable source. Confirm that old acknowledgements cannot change the current task or connection. Record that host/version separately. Do not infer a host installation, a staffed human review service or an external repair from a successful browser fixture.
