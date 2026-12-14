# CSOAI business observations

Runs on the existing mill using Python's standard library and no inference calls.
Every 15 minutes it observes the canonical revenue, GSPC, root, hub-card and x402
catalogue APIs, plus loopback worker health, available Ollama models and workspace
free space. Five official regulatory sources refresh every six hours. The curated calendar was refreshed on 24 November 2026 with source-checked
EU AI Act and Ofgem consultation milestones through 16 January 2027, plus a clearly
labelled internal review. Historical September events remain preserved. This is
not a comprehensive obligations register and is not a legal applicability finding.
Review the official sources and update the calendar again before the period ends.

It is a private operating report, not a public score, legal determination, independent
chain audit or investor traction claim. The existing evidence admission and public
publication pipelines remain authoritative. HTTP 200 does not establish freshness,
index inclusion, card validity or paid delivery. Source text changes are review
candidates only; dynamic page text can produce false positives.

Missing observations remain null. Failed source requests retain a dated last-good
hash, explicitly separate from the failed current attempt. Revenue uses the endpoint's
non-listed-wallet, nonzero aggregates and exact six-decimal USDC unit. A wallet absent
from the configured self-wallet list is not proof of an independent organic customer.
The explicit `repeat_nonlisted_payer_wallets_all_time` and
`repeat_nonlisted_payer_wallets_30d` fields consume the canonical endpoint's
`one_number.repeat_nonself_payers` metric. They require the revenue schema, a measured
payer metric, nonnegative integer counts, a stated definition, zero unreadable
records and an explicit `records_truncated: false`. Missing legacy coverage,
truncation, unreadable records, malformed counts or contradictory totals leave both
repeat counts null and report reasons. The observer does not recalculate wallet
repeats from totals or individual records. The producer requires different recorded
transaction IDs, and the 30-day count requires both settlements in that window.

Qualified values are source-reported counts for the readable, nontruncated recorded
population. Missing transaction IDs or times can undercount actual repeats; a
measured zero is not evidence that no repeat users exist. Wallet repeats do not
establish repeat customers or independently verified chain activity. The legacy
ambiguous `repeat_payers` field, ARR, retention and margin remain unmeasured.
Snapshots retain at most 1,440 observations;
raw responses keep only the latest attempt and are capped at 4 MiB per endpoint.

## Run and validate

```sh
python3 -m unittest discover -s scripts/business-operations -p 'test_*.py' -v
python3 scripts/business-operations/observe.py --state /tmp/csoai-observations
# On the existing pod, include the mill's loopback diagnostics:
python3 scripts/business-operations/observe.py --mill --state /workspace/csoai-operations/state
```

Inspect `latest.json`, `DASHBOARD.md`, `sources.json`, and `raw/`. `observed_at`
older than 30 minutes is a missed heartbeat even if the last report was green.
The snapshot's status and alerts report operational failures; the process exits
successfully when it has written an observation, including an unavailable observation.
Unexpected execution failures exit nonzero and leave the prior timestamp unchanged.
The cron discards stdout/stderr, so use freshness and a manual invocation for diagnostics.

## Installation and recovery

Copy this directory to a staging directory on the existing pod, then run
`python3 install.py` to inspect the proposed crontab. `--apply` installs the exact
hashed files under `/workspace/csoai-operations/releases/<hash>/` and adds a single
15-minute job. Tests run before crontab mutation. Reinstallation is idempotent.
Unrelated jobs remain intact. `--retire-command` comments out only an exact matching
cron command; pass each explicitly after auditing it. `--watchdog /path/to/watchdog.sh`
adds `OLLAMA_MODELS=/workspace/ollama-models` to that existing cron invocation,
without changing or restarting the watchdog or worker.

The installer saves the previous crontab and installation receipt. To roll back,
review the current crontab and remove the tagged observer line, restore only the
retired lines you intend to restore, and remove the added watchdog environment
assignment if appropriate. Do not blindly restore an old complete crontab over
other operators' later changes. `/workspace` keeps files across pod replacement;
cron itself belongs to the container and must be reinstalled after replacement.
No pod start command, image, GPU allocation, public endpoint, secrets or signing
boundary is changed. Monitoring the pod from outside remains necessary to detect
pod or scheduler downtime.

`indexes.py` reuses the monorepo's `scripts/interop/x402-bazaar-audit.py` reader,
shipped with the installed release and included in its hash manifest. By default the collector walks PayAI only through its advertised total, comparing observed
entries with the live x402 catalogue. Multi-page offset reads are mutable and do
not prove absence; unseen routes stay indeterminate. An hourly cron checks whether a daily scan is due;
failed scans retry no more than once per six hours, retain last-good results as
historical, and have a 15-minute process timeout. No challenge, purchase, listing
submission or upload is made. The selection-specific `indexes-<hash>.json` records attempts and last-good
observation separately; the business report reads the PayAI selection and reports unavailable until it exists. Legacy `indexes.json` is retained as historical state. This does not classify index metadata as current or stale.

To scan only PayAI against the live catalogue without writing state:

```sh
python3 scripts/business-operations/indexes.py --state /tmp/csoai-observations --collect --index PayAI
```

Omit `--collect` to store this selected scan in a selection-specific state
file. Selected scans cannot suppress the schedule or replace the historical
result of another selected scan. The default uses selection-specific PayAI state, leaving earlier all-index state untouched. Index names are those exposed by the
installed reader; repeat `--index` to select more than one.

Source-change flags remain pending across later unchanged or failed reads. After
reviewing the changed official text, an operator can clear that source's `changed`
flag in `sources.json` while holding `observer.lock`; preserve the last-good hash
and record the review separately. The observer does not silently clear a review item.
