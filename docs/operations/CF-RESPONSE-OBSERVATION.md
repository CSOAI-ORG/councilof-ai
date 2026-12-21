# Cloudflare response observation v1

The frontier runner can retain a separately versioned, metadata-only observation
of an existing Cloudflare response. This is a diagnostic sidecar, separate from
measurement rows, summaries and grading. It does not establish the cause of an
empty answer or a model's quality.

## Scope and activation

The option is off by default, including scheduled runs. Use the existing manual
`GSPC Continuous Measurement` workflow's `observe_cf_response` boolean input, or
pass `--observe-cf-response` to `ci/frontier-runner.py` for a governance pulse.
The runner rejects the flag on another lane before fetching its bank.

The sample is the first successful JSON HTTP response for each configured
Cloudflare model's **first governance panel item**. Existing retries are retained;
the observer adds no inference request. Later items and other provider routes are
not observed. A missing entry means that no observation was retained for that
sample; it is not proof of an empty response or of a request that never happened.

The existing payload, temperature, token budget, model selection, prompt,
answer extraction, grader, `rows.jsonl` and `summary.json` remain unchanged.
The optional file is `out/cf-response-observation-v1.jsonl`, retained in the same
GitHub Actions artifact. It is not sent to the Hugging Face mirror or added to the
`ci-results` summary series. A reused output directory starts a new sidecar.

## Retained fields

Each record identifies schema `cf-response-observation-v1` and binds the sample to
the configured requested model, governance item index zero, hashes of the scenario
and actual prompt, and validated run/source identifiers when available.

The response projection retains only:

- HTTP status, closed JSON-type names, presence and lengths;
- whether the provider-reported model matches the requested model; its value is
  emitted only on that exact match, and arbitrary returned identifiers are omitted;
- a known finish-reason enum, with unknown strings represented by type/length only;
- content, reasoning, refusal and tool-call shape/length metadata;
- available prompt/completion/total/reasoning token counts, accepting only integers
  between zero and `2**53 - 1` and rejecting booleans, strings, negatives and floats;
- an allowlisted view of the actual requested generation parameters, including
  presence/type information for omitted reasoning settings.

Lengths count Unicode code points for strings, items for arrays and keys for
objects. They do not disclose the strings or keys. Missing, null, empty string,
empty array and empty object remain distinct.

The sidecar never copies answer, reasoning, refusal or tool-argument text, prompts,
arbitrary response fields, header values, account identifiers or credentials.
Observation initialization/capture errors emit a fixed warning and do not change
the original request result or measurement behavior. A run with such a warning
does not establish complete diagnostic capture.

## Interpretation and checks

A provider-reported `length` finish with token usage is an observation supporting
investigation of a budget stop. It does not prove that a requested limit was
honored. Reasoning-field presence does not establish a final answer. A content
array/object identifies a response shape for review; v1 does not add an extractor
or change the grader to accept it. Missing usage or finish metadata leaves the
cause unresolved.

Run the offline contract and existing pulse-coverage checks:

```sh
python -m unittest discover -s ci -p test_cf_response_observation.py -v
python -m unittest discover -s ci -p test_pulse_guard.py -v
```

Synthetic fixtures exercise content minimization, malformed metadata, counter
bounds, retry parity, diagnostic failure isolation and byte-identical measurement
rows/summaries with the option on and off. No fixture sends an inference request.
