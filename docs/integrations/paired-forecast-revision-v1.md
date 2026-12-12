# Local paired-forecast revisions, version 1

This contract extends the existing Experiment Studio with a private input artifact that can be exported, reopened, revised and scored locally. It introduces no server store, collector, scheduler, model call, signing path or authority event. The frozen revision is a plan with `NOT_RUN`; a user's local arithmetic calculation returns a separate receipt compatible with the existing public Forecast Replay. Running does not mutate the plan or authenticate the supplied outcomes.

## Source and arithmetic

The scorer and recursive result-equality function are copied **verbatim** from `public/benchmarks/forecast-replay/index.html` at commit `50ee18b9cfa981a11684b85fa48a86cbb6f8f4d6`. The full file SHA-256 is `492585a5cf21be62f8473378e0dde3e1dd54f1f3f05600980600902abff8defd`; Git blob `b864a5e46db5265cbb6dbcec24f7816cdf3139b6`. It is unchanged from the earlier accepted public scorer. The public file itself is not modified by this integration.

Both forecasts use the same complete pairs. If outcome, reference or candidate is null, both row losses are null, the missing keys remain visible and the row is excluded from both aggregates. Zero pairs produces null aggregates. IDs and input text are preserved exactly; IDs are not trimmed, case-folded or Unicode-normalized for identity. Omitted values, booleans and numeric strings are invalid. No tolerance is added to result replay.

The source pin attached by Studio has exactly `repository`, `revision`, `snapshot_sha256` and `observed_at`. The selected repository revision and source snapshot are metadata, not authenticated original inputs. The UI permits new creation from its existing fresh discovery selection; reopening an existing local revision does not fetch or claim current source freshness. Successors retain the parent's source pin.

## API

All functions are in `client/src/lib/paired-forecast-revision.mjs` and throw an actionable `Error` on refusal.

| Export | Behaviour |
| --- | --- |
| `FORECAST_LIMITS` | Frozen implementation bounds below. |
| `SYNTHETIC_FORECAST_TEMPLATE` | Three synthetic cases, including one unresolved outcome. |
| `inspectForecastInput(inputText)` | Synchronous validation; returns `question`, `total`, `paired`, `missingRows`. Performs no scoring or external work. |
| `createForecastRevision(inputText, sourcePin)` | Async SHA-256 identity creation for root revision 1. |
| `importForecastRevision(serialized)` | Async bounded import, exact schema/field/flag checks and digest rederivation; returns a deep-frozen object. |
| `importForecastRevisionBytes(buffer)` | Raw file-byte entry point: checks the byte bound before fatal UTF-8 decoding, then applies the same revision validation. |
| `reviseForecastRevision(previous, inputText)` | Validates the parent, requires changed raw text, increments revision number and binds predecessor ID. |
| `exportForecastRevision(revision)` | Revalidates and returns `JSON.stringify(revision, null, 2) + "\n"`. |
| `runForecastRevision(revision)` | Revalidates and computes paired Brier locally; returns a separate deep-frozen receipt. |
| `exportForecastReceipt(receipt)` | Rechecks input hash and every score exactly; returns public-compatible pretty JSON without an added newline. |

There is no network or persistence API in the module. Save/reopen means explicit local JSON file export and import. UI changes to the editor must clear displayed results and require saving a successor before running the changed input.

## Exact schema-v1 identity

Envelope schema is `csoai.paired-forecast-revision/1`. The complete top-level key set is:

```text
schema, revision_number, predecessor_id,
visibility, classification, test_state, human_review, rights_review,
execute_authorized, publication_authorized, gspc_admitted, independently_verified,
input_provenance, source_provenance,
source, scorer, input_sha256, input_text, revision_sha256, revision_id
```

The fixed values, in identity order, are:

```json
["private","PROPOSED","NOT_RUN","UNASSIGNED","UNREVIEWED",
 false,false,false,false,
 "USER_SUPPLIED_UNVERIFIED","UNSIGNED_METADATA_NOT_INDEPENDENTLY_VERIFIED"]
```

`input_sha256` is lowercase SHA-256 over `TextEncoder().encode(input_text)`. No formatting or newline normalization occurs. Raw JSON whitespace, key order or line endings therefore affect input identity, even when scoring is unchanged.

Let `T` be the following JavaScript array, in exactly this order:

```text
[
  schema, revision_number, predecessor_id,
  ...the eleven fixed values listed above,
  [source.repository, source.revision, source.snapshot_sha256, source.observed_at],
  [scorer.repository, scorer.commit, scorer.path, scorer.source_sha256, scorer.metric],
  input_sha256, input_text
]
```

`revision_sha256 = SHA256(UTF8("csoai.paired-forecast-revision/1\n" + JSON.stringify(T)))`.

`revision_id = "csoai:forecast-revision:sha256:" + revision_sha256`.

This is a **schema-specific ECMAScript serialization rule**, not a general canonical JSON or cross-language standard claim. The array has only fixed scalar metadata, a bounded integer revision number and the exact input string. Outer object key order does not change identity. No timestamp or random ID is added during creation. Recreating an identical root input and source pin yields the same ID.

The scorer object is fixed to the repository, commit, path and digest above, plus metric `paired-brier-v1`. Unknown scorer pins, schemas, missing/extra envelope fields, inconsistent digests and altered fixed status fields are rejected. The independently enumerated Python golden vector for frozen fixture F05 and the test source pin yields revision digest `9b8c75e385d62a2e3a34fe434371c3cbea563f9b42ace2768a0bc1efa62c7245`.

A root has `revision_number:1` and `predecessor_id:null`. A successor carries the prior verified ID and increments the counter. A standalone imported successor records a declared predecessor; without that earlier artifact it cannot establish the complete ancestry. These unsigned hashes establish internal consistency, not author identity or factual truth. A party can construct a different self-consistent unapproved artifact; recomputing a hash is not a signature or permission. Fixed no-authority flags cannot be changed even with recomputed digests.

## Bounds and compatibility

| Limit | Version-1 value |
| --- | ---: |
| Raw input UTF-8 bytes | 65,536 |
| Serialized revision import UTF-8 bytes | 262,144 |
| Cases | 1–200 |
| Question UTF-8 bytes | 2,000 |
| Raw case ID UTF-8 bytes | 160 |
| Case source-reference UTF-8 bytes | 1,000 |
| Parsed JSON nesting depth | 12, root depth 0 |
| Parsed JSON values | 5,000, including root |
| Revision number | 1–10,000 |

Malformed Unicode is refused rather than normalized. File imports check the raw byte bound and reject malformed UTF-8 before parsing; they never replace damaged bytes with U+FFFD. A leading UTF-8 BOM is consumed as in the prior file reader. The envelope remains deterministically reserialized on export; original outer-file formatting is not its identity. Source repository strings are bounded to 150 bytes and an owner/name form, revision pins require 40 lowercase hexadecimal characters, snapshot digests require 64, and observation times require a valid UTC ISO timestamp. Source rights and input provenance remain unreviewed/unverified. Raw input may retain additional bounded JSON metadata; it is not interpreted as authority. Native JSON parsing semantics apply; identity binds the entire original input text and the resulting explicit envelope fields.

These limits deliberately define a bounded subset of the public scorer's input domain. They do not alter the public scorer. Raising them or accepting a different scorer pin requires a reviewed version/compatibility change.

## Validation and release scope

Run:

```sh
node --test client/src/lib/paired-forecast-revision.node-test.mjs
```

The initial local suite passed 70 tests. Twenty frozen admissible inputs exercise create/export/reopen/run and replay through the exact original handler. Their exported comparison receipts match that handler byte for byte, including decimal arithmetic and zero-pair cases. Sixteen invalid inputs are refused. Additional controls cover identity, source metadata, flags, input/digest tampering, successor immutability, source mutation while hashing, malformed Unicode and exact size/depth bounds.

The frozen fixture artifact SHA-256 is `669eec4fbec7e3e95a20f520483d100f8581f1745dde8bc2a8d44439b8841fc3`. This suite uses its same synthetic inputs; it does not generate new forecast evidence or replace another lane's supported-environment replay. The browser/UI, normal protected CI, production deployment and outside user acceptance require their own receipts. No GSPC score, human review, source-rights clearance or hosted-data acceptance follows from these local tests.
