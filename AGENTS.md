# AGENTS.md — Council of AI monorepo

ONE source of truth. All public surfaces (PyPI, npm, HF, Kaggle, GitHub org)
are GENERATED MIRRORS from this monorepo.

- Never reference internal codenames (SOVOS, sov6, OWEM, SOV-*) in public output
- Measurement credentials, never certification
- Before changing Watchdog intake, human review, working groups, MEOK routes, GSPC scope or public claims, read `docs/governance/council-ai-agent-operating-controls-v0.1.md`, `docs/watchdog/incident-signal-layer.md`, `docs/watchdog/public-watchdog-safe-integration-delta-v0.1.md` and `docs/watchdog/readiness-gap-register-2026-10-31.md`. Use the daily-index schema for the report contract; process evidence must reuse `csoai.evidence-event/0.1` and the existing `csoai.hitl-authority-effect/0.1` profile.
- These controls and the SAFE-aligned integration delta are DRAFT/PROPOSED until an authorized human adopts exact versions. Do not claim global coverage, an operating Public Watchdog service, or a 34th live GSPC axis from draft code or catalogues.
- Do not ingest report text or personal data, route a real report, contact a reporter, or execute a remediation until source rights, privacy controls, a qualified human rota and case-specific authority are recorded.
- Package rename: sovos-* → csoai-* (e.g. sovos_core → csoai_core)
- Never git add -A (multi-lane)
- Lane coordination, owner asks, lane requests and handoffs live in the private repo `CSOAI-ORG/councilof-ai-internal` (`from-public-repo/LANE_COORDINATION.md`, `from-public-repo/OWNER_ASKS.md`, `from-public-repo/LANE-REQUESTS/`). This repository is public: never write internal notes, key locations, credential state or agent disputes here; the root `.gitignore` blocks the old file names.
- Deploy: **GHA on master only** (push to master triggers `deploy.yml`; direct wrangler is owner-only per DEPLOY-LOCK.md)

## Outside people's contact details never go into this repository

This repository is public, and so is every branch, commit message, pull request and comment in it. Never put the
email address or other contact details of anyone outside Council of AI into any of them, and never their
correspondence: keep drafts, replies and contact lists in private records. Deleting a line later does not clean
git history or PR pages.

The `outside-email-addresses` job in `pr-gates.yml` (`scripts/privacy/test_outside_email_addresses.py`) fails a
PR when any tracked file, the PR's title or description, or its commit messages hold such an address. Our own
domains, role mailboxes such as `security@`, example domains and the reviewed exceptions in
`scripts/privacy/outside-email-allowlist.txt` pass. A personal address of our own, such as a Gmail account, does
not: use a councilof.ai address. Never add a person's own address to the allowlist to get a PR through; remove it.

Before anything is uploaded to Hugging Face or Kaggle, run `scripts/privacy/publication_gate.py <folder-or-archive>`:
the same detector, but over the exact bytes about to leave, inside .tgz/.zip/.gz too, plus credentials, backup-shaped
entries (.git, .env) and the private list. It fails closed (exit 2 when it cannot read something).
`scripts/privacy/test_publication_gate.py` fails a PR if a workflow uploads without it.

## The GSPC grader has exactly one home

`harness/gspc-top100/mill_hub_queue.py` — `read_label()` — is the grader the board's
signed cards were produced with. `harness/arena/axis_arena.py`'s `score()` is a
DIFFERENT, lenient grader (word overlap; `"no"` is a substring of `"not"`), so a
number produced with it is not a board number. Import the mill's grader; never
re-implement it. `harness/bench/run_bench.py` is the runnable surface over it.

## Platform flavours are rendered, not hand-written

`scripts/harness-x/render.mjs` emits one plugin into every platform's format
(Claude, Cursor, Grok, Antigravity, Kimi). A flavour added here needs (a) a target
row in `council-os/distribution.json`, (b) `STEPS[id]` in the renderer, (c) a
`published_channels` row, (d) that platform's own rules held in CI. Kimi's rules
live in `scripts/harness-x/kimi-plugin.node-test.mjs` because Kimi's validator is
inside the Kimi application and CI cannot run it.

## HITL: configuration and human acceptance are separate

The endpoint and console are implemented in `functions/api/hitl.ts`,
`functions/api/_hitl.ts` and `client/src/components/HitlConsole.tsx`.
The operator binding used by the implementation is `HITL_DECIDE_TOKEN`.

A read-only observation on 2026-10-30 at 10:14:52Z returned HTTP 200 from
`https://councilof.ai/api/hitl`. It reported a bound decision store, configured
operator token and signing key, and an open recording path. The bounded receipt
is `docs/operations/hitl-configuration-readback-20261030.json`. This supersedes
the earlier note that the endpoint was unbuilt or returned 404; it is a dated
observation, not a promise about future configuration.

Configuration does not establish a genuine human's identity, consent,
competence, current execution authority, or successful durable decision.
A recordable decision is not permission to execute a tool. Preserve those
separate acceptance requirements; do not manufacture an operator or treat an
automated test as a human decision. Check the current deployment before making
a current readiness claim. The readback sent no POST or decision.

## Authority when an agent action takes effect

When adding or changing a consequential agent action, identify the receiver
that owns the final write. Bind the authenticated principal, operation ID,
resource revision, exact arguments, current policy and authority epoch. Have
the owner check scope, expiry, revocation and one-use status atomically with
the effect. Hold the action if the owner cannot establish current authority.
Queues and retries need the same check at the destination. Reconcile an
unknown outcome before retrying. A signed historic approval can remain valid
after authority changes.

Include a positive control, a policy change between approval and effect,
an expiry boundary, a duplicate attempt and receiver readback. For the local
reference see harness/authority_adapters/README.md. State which boundaries
are only observed or simulated. Keep process reporting on the existing
evidence event and authority-effect profile.

## Publishing a page or a machine surface: what the two gates actually scan

Both gates run in CI after the build, so they fail the **PR**, not the page. They are not the same
gate, and their scopes are not the same scope. Read this before publishing anything under `public/`.

**`scripts/brand-gate.mjs` — the brand gate.** It scans the **visible text** of every shipped
`.html` and `.svg`, and a published `.json` **only in the keys that RENDER**: `name`, `title`,
`label`, `headline`, `criteria`, `tagline`, `cta`, `heading`, `display_name`, `badge_name`. A
whole-body JSON scan was tried first and produced 28 false positives out of 30, because this
estate's JSON says the honest thing in semantic negation keys (`claim_boundary`,
`does_not_establish`) and quotes retracted claims in a register. **So the same wording can be
published in a JSON file and refused on a page** — that is a scope difference, not a contradiction.
Every rule carries an `allowOn` and a `nearAllow`, and `nearAllow` is tested in a **±90-character
window** around the hit: a disclosure ("no certificates", "superseded", "not 2 Nov") is allowed;
an assertion is not.

**`scripts/link-gate.mjs` — the link gate.** It scans every published `.json` for absolute
`councilof.ai` URLs and requires each one to resolve to a path the site actually serves. It is a
**ratchet**: known-dead targets are listed in `scripts/link-gate-baseline.json` and grandfathered,
and any **NEW** dead same-origin URL fails the build.

**The convention that satisfies it:** an unserved same-origin path is published as `path:/…` with
its host and path in separate fields, **never** as a full URL; third-party URLs are published whole.
The shape is in `public/interop/subject-axis-live-20261027/audit-laneA-CJ-01-CJ-50.json`.

**Evaluate both before pushing.** The two gate scripts want a built tree, which a machine without a
checkout does not have. Fetch the rules from master and run them against the candidate bytes
instead: the brand gate's `RULES` array is an `eval`-able literal in the source, and the link
gate's rule is the same-origin check above. A page's own absolute URLs are checked against the
**live** site, because that is the question that actually matters for them.

## Bulk data and compute live on RunPod, not on the workstation

The estate's backend is paid RunPod. The local disk is for source, not for bulk, and a full local
volume is an operational blocker for the estate's own measurements.

| | |
|---|---|
| CPU pods | 4 running: `estate-scratch-20261028`, `meok-him-production-20261027`, `council-os-benchmark-live-20261027`, `csoai-build-cpu-writer-20261001` |
| network volumes | 4, **1.5 TB total**: `estate-scratch-20261028` (400 GB) · `csoai-backup-ro` (800 GB) · `sov-workspace-mtl4` (200 GB) · `council-os-benchmark-data-20261027` (100 GB) |
| GPU | A100 SXM4 80 GB and MI300X 192 GB are available on demand; do not start one without the owner's OK |
| credential | `~/.runpod/api_key` and `~/.runpod/config.toml` — **not** `config.json`; `runpodctl` is the CLI |
| the pod→Oracle route | the pod holds a scoped key in Oracle's `authorized_keys`, so a bulk pull runs **pod→Oracle directly** and the workstation only brokers the key |

HuggingFace is the estate's publication surface for measurement records (the `csoai` organisation),
but the token on the workstation was **rejected by the Hub** on 2026-11-01 (`Invalid user token`).
A working write token is needed before the Hub is used from a machine.
