# Shared authority checks for agent runtimes

Experimental Strands and OpenAI Agents SDK adapters share the host contract used by
the LangChain harness. They are tested repository integrations, not published
packages or deployed human-authority services. The frozen charter, GSPC graders
and generated reader packages remain unchanged.

The workflow is one exact proposal, an authenticated host decision, bounded
execution and independent effect readback. Framework approval UI and model scores
do not replace the host decision.

| Runtime | Exercised scope | Checks |
| --- | --- | ---: |
| Strands 1.62.0 | Actual Agent loop, Before/AfterToolCallEvent, review interrupt/resume and final ExecuteToolStage middleware | 18 |
| OpenAI Agents SDK 0.24.0 | Actual Runner, local FunctionTool approval/rejection, serialized RunState resume and input/output guardrails | 27 |
| LangChain 1.4.7 / LangGraph 1.2.18 | Existing synchronous/asynchronous and batched/per-call review paths, now using the shared core | 43 |

The models and approval registry are synthetic. Tools write to owned temporary
files; tests independently inspect their contents and count writes. Socket
networking is blocked during tests. No provider request, real human credential,
private production record or third-party account is used.

## Run and retain evidence

From the repository root, in a separate Python 3.12 environment:

```sh
python -m pip install -r harness/authority_adapters/requirements-test.txt
python -m pip check
python harness/authority_adapters/retain_checks.py --output /tmp/authority-run-unique
```

Choose a new directory; existing output is never replaced. The retained example
is in `receipts/2026-10-29/`. Its manifest records exact source hashes, installed
SDK versions, observed times, individual JUnit cases and the bypass effect
readbacks. Logs and JUnit records remain beside it.

The runner disables the strict host-result check in a disposable source copy.
Each SDK then creates the forbidden fixture write and its unissued-approval test
fails. Import errors, skipped tests or failure without that write do not count as
successful detection. Original source hashes must remain unchanged. This proves
that the instrument detects this defect, not every possible defect.

The existing `packages/evidence-fabric/event.py` builder and full JSON Schema
validator produce an unsigned `csoai.evidence-event/0.1` record with `value: null`.
Assertion failure, unavailable evidence and a failed discriminating control remain
separate states. The event is not a model score, GSPC board result, real human
authority-effect receipt or independently witnessed observation. No new receipt
schema, signing key or release authority is introduced.

The LangChain suite retains its separate requirements and command:

```sh
python -m pytest -q harness/langchain-authority/test_authority.py
```

Direct dependency pins qualify the tested versions; this is not a complete
hash-locked transitive supply-chain manifest. Keep the repository tree together:
the LangChain module now imports `harness.authority_adapters.core`.

## One trusted host contract

`DispatchGate` takes an immutable `HostBinding`, a synchronous
`verify_and_consume(scope)` and/or asynchronous `averify_and_consume(scope)`.
Only Boolean `True` permits dispatch. Missing state, exceptions, cancellation
and other return values deny it. The verifier is deployment configuration, never
model arguments, checkpoint data or an arbitrary SDK approval object.

The host must authenticate the issuer and authorized principal; bind exact tenant,
audience, resource, action and input; verify policy/runtime versions, current
authority epoch, validity and revocation; and atomically consume authorization
in durable cross-worker storage. SDK/model call IDs must be namespaced by the host
workflow. Changed requests require fresh exact authority. This core supplies no
identity, signature trust, credential enrollment or replay database.

Arguments use RFC 8785 canonical JSON and SHA-256. OpenAI parsing rejects duplicate
keys, nonfinite values and non-object JSON before verification. The host must also
bind injected context, credentials, schema defaults, destinations and runtime
limits used by the tool. Object identity alone does not authenticate implementation
bytes. Revocation can race dispatch, so the downstream executor must enforce its
own current lease/epoch and exact effect scope.

Reuse the responsibilities in the
[existing Layer-0 contract candidate](https://github.com/CSOAI-ORG/councilof-ai/blob/0fb6f55f18a582f5d562cebe917448c70dd852a2/packages/layer0-js/APPROVAL-CONTRACT.md).
Do not assume canonical hashes equal that JavaScript wrapper's current
`JSON.stringify` hashes, or that service transport credentials are human approval.
The actual host must explicitly qualify these joins.

## Strands: observe hooks, enforce at execution

Create `StrandsAuthorityMiddleware(gate, {tool.tool_name: (tool, version)})` and
call `install(agent)` **last among ExecuteToolStage Wrap handlers**. Earlier Wrap
handlers are outermost. The authority gate then sees argument/tool changes made
by before-call hooks and input middleware. A substituted unpinned instance fails.
Do not put a mutator, alternate executor or retry below this boundary.

`ToolObservations` captures BeforeToolCallEvent/AfterToolCallEvent snapshots. Its
priority 50 follows default-priority hooks: after-call callbacks reverse registration
order within their priority group, so merely registering last is insufficient to
observe a final retry request. Higher-priority callbacks can still change events.
Review the complete chain; observation order is not enforcement.

Boundary attempts record DENIED or AUTHORIZED_FOR_DISPATCH. A requested retry
re-enters host verification and cannot reuse the fixture lease. Hook outputs remain
SDK/tool reports: a tested hook can rewrite a denied result into a success message
without creating a file effect. In-process observations need a separately qualified
retention sink before crash durability can be claimed.

The review hook in these tests is synthetic. The real host must persist the latest
authenticated decision and revoke prior authority before resuming a rejection.
Background tasks, nested agents and streaming partial effects remain unqualified.

## OpenAI: approval and guardrails remain separate

`with_host_authority(function_tool, gate=gate, version=version)` copies the local
function tool, forces `needs_approval=True` and preserves its guardrails. The final
callback checks exact host scope after approval, input guardrails and start hooks.
Context/schema/callback mutation during authorization is rejected before invoking
the captured implementation.

Runner approval, rejection and serialized resume were exercised. An older serialized
state cannot reset the host's consumed-approval registry. The fixture registry is
in memory; durable restart recovery still needs real host acceptance. SDK failures
can wrap `AuthorityDenied` in `UserError`; tests check the cause and file readback.

Input-guardrail rejection consumes no authority and prevents dispatch. Output-
guardrail rejection happens after the file write and cannot undo it. Retain the
effect separately from the response shown to the model. Tests inspect the callback
and returned items directly, not a result-summary field alone.

Only plain local FunctionTool execution is qualified. Hosted tools, shell, computer
use, remote MCP, nested agent tools, handoffs and streaming recovery need separate
acceptance. Argument-edit tests at the direct callback boundary are distinct from
serialized SDK resume tests; no paused-proposal editing UI is claimed.

## Receiver verification of a retained qualification

From a trusted repository checkout, with `jsonschema` available, a receiver can
check the existing bundle without installing an agent SDK, calling a provider or
executing code supplied in the evidence:

```sh
python packages/evidence-fabric/verify_qualification.py \
  harness/authority_adapters/receipts/2026-10-29 \
  --expected-manifest-sha256 fa013956862c27a4c645cc156a8aee44296dad9a223703e5aaedbeac9b275b46 \
  --source-root .
```

Choose the expected digest independently, for example from a reviewed commit or
a separately authenticated handover. Taking a digest from the same untrusted
bundle checks self-consistency only. The command checks the manifest, log and
JUnit bytes, individual case identities, 45-case/two-SDK inventory, negative
controls, reported effect readbacks, observation window, source pins and existing
event/schema binding. With `--source-root`, it also compares the listed source
bytes and the described core mutation. It does not import received source.

The output is a diagnostic summary, not another receipt schema. Exit 0 and
`MATCHED_EXPECTATION` mean the retained accounting matches the selected manifest.
Read `qualification_state` separately: an internally consistent failure record
is still a failure record. Missing expectations or unreadable evidence return
`UNCHECKABLE` (exit 2); contradictory bytes/accounting return `MISMATCH` (exit 1).
Signatures remain `NOT_VERIFIED`, and human authority and production acceptance
remain `NOT_ESTABLISHED`. It does not rerun the producer, prove producer honesty,
verify current revocation, or establish a SLSA level. Only listed source files are
covered; extra files and installed dependencies are outside that comparison.

Use a stable local copy; concurrently writable hostile directories are not a
supported trust boundary. Evidence sizes are bounded, duplicate JSON keys and
JUnit identities are rejected, and source paths cannot traverse outside the
chosen root or use symlinks. A changed test selection or SDK pin needs a new
qualification method version; historical v0.1.0 evidence is never rewritten.

This applies the consumer-expectation principle in
[SLSA verification guidance](https://slsa.dev/spec/v1.2/verifying-artifacts/)
to the existing Council evidence format. It neither emits SLSA provenance nor
claims SLSA conformance.

## Charter, GSPC and release boundary

This follows default deny and exact authority (articles 2–5), separate research and
bounded execution (7–8), bound effects and separate verification (10–11), and explicit
failure/role separation (18–20). The charter remains unchanged. GSPC evidence informs
review; it grants no execution permission. Reuse the existing authority-effect
record for the eventual real proposal/decision/invocation/effect/verification chain.

Production acceptance still needs a real enrolled operator, a qualified host
authority service and executor, durable replay/revocation, least privilege,
post-dispatch cancellation and unknown-outcome handling, retained evidence and a
separate receiver's reproduction. Never automatically refund a consumed lease or
assume a rejected response reversed an effect. Package release remains with the
existing generator and protected release lane.

Sources: installed pinned SDK code; Strands
[hooks](https://github.com/strands-agents/harness-sdk/blob/409cb540d2c9318a2304b379d52a56c9bd48e29a/strands-py/src/strands/hooks/events.py)
and [middleware](https://github.com/strands-agents/harness-sdk/blob/409cb540d2c9318a2304b379d52a56c9bd48e29a/strands-py/src/strands/middleware/README.md);
OpenAI [guardrails and human review](https://developers.openai.com/api/docs/guides/agents/guardrails-approvals).
The Strands commit is a discovery snapshot, not an assertion of the exact wheel
build. Adapter code is original; dependency licences and notices remain separate.

## Checking authority at the effect

Use `with_effect_authority` for OpenAI and `StrandsEffectMiddleware` for Strands
from [effect_adapters.py](effect_adapters.py). LangChain carries the invocation
in its existing middleware. The original dispatch-only entry points remain
available for the pinned October qualification. For the additional signed cases,
install `cryptography==51.0.1` alongside the SDK test requirements. A handler
that writes must use a resource-owned conditional operation. See
[the local reference](local_effect.py) and [signed policy-change cases](test_effect.py).
A normal handler with direct write access can still bypass this example.

The host supplies an authenticated current projection and owns its update path.
The local example uses a single SQLite file for that projection and the effect.
After acquiring the writer lock, it compares principal, tenant, audience,
workflow, resource, policy revision, authority epoch, tool version, call ID and
canonical argument digest. A conditional INSERT checks the current state and
the database clock in the same statement, with an exclusive expiry. The primary
key prevents reuse across connections. Updating authority and recording an
effect therefore serialize. The marker is the entire synthetic effect.
The independent database connection observes what persisted.

Use a unique operation ID across retries, including after a restart. The host
must bind it to the approved workflow and prevent a model from inventing a
new grant by changing that ID. A missing, stale or revoked grant holds the
write. Reconcile an uncertain commit by operation ID before retrying. A local
cancellation flag is advisory. Durable cancellation belongs in the same
authority projection as revocation. A remote queue must recheck at its worker
and at the resource transaction. An earlier SQLite marker cannot authorize
a later payment, publication, tool call or other external effect.

The test suite exercises eight action names with synthetic keys and owned
markers. It establishes local behaviour only. The production owner must
demonstrate freshness of its authority source, removal of alternative write
paths, and receiver readback. Keep policy history for historical verification.
Use the existing evidence event and authority-effect profile for reporting.

### Lost acknowledgement

Run `python -m harness.authority_adapters.test_reconcile` from the repository root.
A trusted reader can use `reconcile_marker(database, original_scope)` to reopen
the owned marker store read-only. OBSERVED means the stored scope digest
matched. CONFLICT means an operation key matched with different contents.
NOT_OBSERVED describes one snapshot. UNKNOWN covers unavailable or ambiguous
evidence. None of these findings authorizes a retry or releases protected data.
The host still owns read access and database integrity. The readback checks a
local marker, with no inference about external delivery or payment settlement.
