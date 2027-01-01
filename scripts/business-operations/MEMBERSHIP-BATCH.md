# Offline membership research batches

`prepare_membership_batch.py` turns a retained organisation catalogue into a
bounded set of **DRAFT / UNSENT** research reports for human review. It uses
Python's standard library, including `fcntl` on Unix. It performs no web fetch,
outreach, submission, delivery, payment or billing action.

## Inputs

The catalogue is a JSON object with a `rows` list. Optional top-level `schema`,
`as_of` and `sources` describe its provenance; `sources` is retained in the output
registry. A typical row is:

```json
{
  "row_id": "retained-source:example",
  "source_id": "retained-source",
  "name": "Example Ltd (member)",
  "homepage_url": "https://www.example.org/",
  "source_url": "https://source.example/members",
  "source_revision": "exact-retained-revision",
  "membership_tier": "Member",
  "scope": "Members category"
}
```

Every original row is preserved under its entity's `source_rows`. Exact identity
uses Unicode-normalised, whitespace-collapsed, case-folded name plus HTTPS
hostname. A terminal `(member)` display suffix and leading `www.` are removed;
URL paths do not distinguish entities. Different names on one host remain
separate. Shared hosts and matching names on different hosts produce identity
review candidates, never automatic alias merges. Missing names or unusable HTTPS
identities remain separate held records. Entity IDs are stable SHA-256 values.

The optional capabilities file is a JSON list. Supported record kinds are:

- `capability`: typically `capability_id`, `name`, `status`, `scope` and `evidence`.
- `warm_lead`: `organisation_name`, `homepage_url`, `source_url` and `description`,
  with any retained provenance fields.

An exact normalised name-and-host warm-lead match gets selection priority. Other
eligible entities follow normalised name and hostname order. A pointer to a
technical discussion does not establish endorsement, adoption or buying intent.
An absent capabilities file is allowed and explicitly reported as missing
capability evidence. Retain the original input files for reproducibility.

## Run and test

From the repository root:

```sh
python3 scripts/business-operations/prepare_membership_batch.py \
  --catalogue input/catalogue.json \
  --capabilities input/capabilities.json \
  --state /tmp/membership-research-state \
  --batch-size 50

python3 -m unittest discover -s scripts/business-operations \
  -p 'test_prepare_membership_batch.py' -v
```

`--state` is required. The input paths above are also the defaults. Batch size
defaults to 50 and accepts integers from 1 to 100. The current human-review queue
is capped at **100 organisations in total**. An unchanged rerun skips current
drafts and prepares the next due organisations up to the available capacity.
With sufficient eligible rows, default runs prepare 50, then another 50, then
zero while the queue remains full; existing draft bytes are preserved.

**Consuming reviewer dispositions is not implemented yet.** There is no command
to approve, reject or drain review entries. Never hand-edit `state.json` or other
output files to claim approval, delivery, eligibility or acceptance.

## Outputs and counts

| Output under `--state` | Purpose |
| --- | --- |
| `registry.json` | All entity records, original source rows, provenance and holds |
| `alias_review_candidates.json` | Identity questions; no automatic merging |
| `batch.json` | Only the new draft entities selected in this invocation |
| `human_review_queue.json` | Current review entries, capped at 100 |
| `drafts/<entity_id>.md` | Individual DRAFT / UNSENT reports |
| `receipt.json` | Input digests, exact counts, selection and invalidation details |
| `state.json` | Authoritative checkpoint written after the derived outputs |
| `invalidated/<prior_input_digest>/` | Explicitly invalidated prior state and drafts |

The receipt's `counts` fields have distinct denominators:

| Field | Meaning |
| --- | --- |
| `imported` | Number of original catalogue rows |
| `unique` | Number of resulting entity records |
| `duplicate` | `imported - unique`, from exact identity consolidation |
| `batch` | New drafts prepared in this invocation |
| `queued` | Current human-review entries, including previous batches |
| `held` | `unique - queued`: entities outside the current review queue |

`held` is a work-queue count. The separate `billing_held_entities` count covers
every entity, including drafted organisations. As an example, the retained
2,762-row catalogue used for the initial check produced 2,626 entities, 136
consolidated duplicate rows and 26 alias-review candidates. Its first default
run produced 50 drafts, 50 queued entities and 2,576 entities outside the queue.
These are input-specific processing counts, not customer or sales metrics.

## Evidence and invalidation

The report's scope hypothesis asks whether bounded review could keep agreed
evidence and source versions current. It is **not a company-specific verified
problem finding**, a confirmed delivery capability or safety certification.
Catalogue participation is the supported observation. Budget owner, buying
intent and ranked status remain `UNKNOWN`; delivery remains `UNSENT`.

Both input files are pinned by exact byte digests. Any catalogue or capabilities
digest change invalidates prior current drafts and review entries, archives them
with an invalidation marker, and starts a new bounded selection. Adding a
previously absent capabilities file also changes the input identity. Formatting
or metadata changes can therefore trigger invalidation. A missing or modified
current draft is regenerated instead of being treated as completed work.

All state operations run under an exclusive `fcntl` lock. Each written file is
replaced atomically; `state.json` is the authoritative final checkpoint, rather
than a claim that all output files change as one filesystem transaction.

## Commercial independence

Existing policy declines payment from ranked organisations. This preparer does
not establish an organisation's ranked status or commercial eligibility and
does not override that policy. Billing remains **HOLD pending eligibility
review for every entity**. A draft, a review entry, a membership listing or a
technical-engagement pointer cannot establish permission to charge or imply
delivery, endorsement, adoption, acceptance or an approved commercial proposal.
