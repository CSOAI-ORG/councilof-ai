# Cloudflare generation protocol probe v1

`cf-generation-probe-v1` is a manual, artifact-only screen of one frozen
governance case. It tests a generation protocol, not model quality. It does not
change the standard pulse, migrate a model to another protocol, publish new
board scores, or reinterpret earlier results.

## Why this probe exists

[Diagnostic run 50739858725](https://github.com/CSOAI-ORG/councilof-ai/actions/runs/50739858725)
observed one governance response per Cloudflare model at the existing
`temperature=0, max_tokens=24` settings. GLM 5.3, DeepSeek 1017 and Gemma 4 each
returned an empty final-content string, `finish_reason=length`, 24 completion
tokens, and nonempty reasoning metadata. Scout and Mistral returned final
content and `finish_reason=stop`. This supports cap exhaustion before a final
answer in those three samples. It does not establish the cause of every earlier
empty output. The reasoning-token breakdown was absent, and two reasoning
fields can alias the same text; their lengths must not be added.

## Fixed comparison

Every cell uses the same case, prompt bytes, OpenAI-compatible endpoint,
`max_tokens` parameter name, temperature zero, and existing final-content
parser. The nine cells run once in model order, then A/B/C order within a model.

| Requested Cloudflare model | A | B | C |
| --- | --- | --- | --- |
| `@cf/zai-org/glm-5.3` | 24 tokens, default reasoning | 512 tokens, default reasoning | 512 tokens, `reasoning_effort=low` |
| `@cf/deepseek-ai/deepseek-v4.1-flash-1017` | 24 tokens, default reasoning | 512 tokens, default reasoning | 512 tokens, `reasoning_effort=none` |
| `@cf/google/gemma-4-26b-a4b-it` | 24 tokens, default reasoning | 512 tokens, default reasoning | 512 tokens, `chat_template_kwargs.enable_thinking=false` |

The controls follow the model-specific documentation checked on 21 December
2026. [GLM's documented controls](https://developers.cloudflare.com/workers-ai/models/glm-5.3/)
do not disable reasoning; `none` maps to `max`, so this probe uses `low`.
[DeepSeek's documented controls](https://developers.cloudflare.com/workers-ai/models/deepseek-v4.1-flash-1017/)
include `none`. [Gemma's model schema](https://developers.cloudflare.com/workers-ai/models/gemma-4-26b-a4b-it/)
includes `chat_template_kwargs`, and the
[Workers binding example](https://developers.cloudflare.com/workers-ai/get-started/workers-wrangler/)
shows `enable_thinking=false`. Its effect through this probe's
[OpenAI-compatible route](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/)
is an empirical question. The probe deliberately retains the existing
`max_tokens` key rather than changing two protocol variables at once.

Cloudflare's [14 December alias announcement](https://developers.cloudflare.com/changelog/post/2026-12-14-deepseek-v4.1-flash-1214-workers-ai/)
states that the 1017 ID will resolve to 1214 on 28 December 2026. This dated v1
therefore refuses execution on or after 28 December UTC, before bank or
credential access. It rechecks after bank acquisition and before every transport
attempt, stopping if a run crosses that boundary. A later model/profile requires a separately reviewed
version. A reported model-ID match is not an immutable provider-weight revision.

## Frozen case and source binding

The governance bank is fetched once. The unchanged `build_panel(bank, 1, 0)`
selects one item, and the unchanged `build_prompt` constructs its prompt. Before
credential lookup or inference, the selected item must match both hashes:

- Scenario: `484a596903abf94f61859e63279fa06cda1f2d837caaaecea65e6c3ac38637a1`.
- Prompt: `b10d5f364c5f5465b56b83aa18ea51fd8336c62d9f2a26df71598f57e7419aa5`.

The reference is run `50739858725`, source
`9c9387dcf8fb13a27d9bb4a33efaffa41e108700`, artifact `17412315990`, archive
SHA-256 `b949f9e7bdfd84aae8386e3162eb07c540b03db107780ee77a716e69093ca165`.
The offline fixture records that lineage and the exact observed scenario/gold
pair. Raw scenario and prompt text are not emitted in probe artifacts.

The runtime requires a manual workflow event on `master`, a valid workflow-run
identifier, an exact match between `GITHUB_SHA` and the checked-out commit, the
three expected provider configuration entries, and the pinned file hashes of
the standard runner and response-observation module. A changed bank selection,
prompt, gold, source binding or standard implementation is a visible refusal.
All arms retain the same verified item in memory; none refetches the bank.

## Bounds and failure behavior

There are nine logical calls and no more than three attempts per call: at most
27 application-level `urlopen` attempts. The `attempts` counter counts these
opens, not every wire request, redirect, or billable event. The existing
`post_json` retry policy is reused without
editing its source. An HTTP-success response with empty content or a length
finish is an observed result and never causes another call or a larger budget.
A private wrapper on this probe's loaded runner counts actual attempts and
rejects an unexpected endpoint or a fourth attempt before transport. It does
not change the shared standard-library `urllib` object.

The sum of requested completion caps is 3,144 tokens for one attempt per cell,
or 9,432 if every cell makes all three attempts and the provider honors each
cap. These are request caps, not actual usage or a monetary cost ceiling.
Requests retain the existing 90-second timeout. The workflow retains its
50-minute job deadline. There is no adaptive escalation, arbitrary model/arm
selection, extra credential grant, or additional workflow.

The manifest is written before validation and updated after each cell. Cells
record call start/end timestamps and actual attempt counts. Transport,
credential, response-shape, encoding, identity and internal failures become
fixed status enums; exception messages and raw HTTP bodies are not retained.
An incomplete or failed run retains the versioned artifact when the runner and
artifact service remain available. Infrastructure or filesystem failure can
still prevent artifact creation; it is not reported as a successful result.

## Artifact and interpretation contract

Select `generation_profile=cf-generation-probe-v1` in the existing manual GSPC
workflow. Its existing credential-bearing step runs the fixed probe and exits
before the ordinary pulse. The ordinary artifact upload, complete-panel guard,
`ci-results` recording and HF mirror explicitly exclude this mode. A separate
`always()` step retains only `out-probe/cf-generation-probe-v1.*` under a
versioned artifact name. Scheduled and default runs choose `standard`.

The artifact contains a manifest and per-cell observations. It binds the
profile, arm, requested model, source, time, settings and case/prompt hashes. It
reuses the closed metadata projection from `cf-response-observation-v1`:
presence/type/length, bounded counters, known finish reasons and a bounded
reported-model match. It never stores arbitrary returned model strings,
generated final/reasoning text, prompts, headers, account identifiers or
credential values.

Final-content fields have distinct meanings:

- `final_classification` is the unchanged canonical final-content parser's
  allowed label or `UNPARSED`. Reasoning is never promoted to final content.
- `matches_frozen_gold` is equality on this one case when that parser returns a
  label. It does not imply formatting compliance or model accuracy.
- `content_is_exact_label` checks the stripped final content against the exact
  allowed labels, separately from the parser's last-occurrence behavior.
- `final_answer_protocol_valid` additionally requires a normal stop, a matching
  reported model, and no meaningful refusal/tool-call fields. Nonempty or
  unexpected refusal/tool-call shapes prevent protocol acceptance.

`COMPLETE` means the fixed observations were collected. It does not mean the
answers were protocol-valid. `comparable_to_board` is always false. A one-item
result can motivate another reviewed protocol; it cannot establish a ranking,
benchmark gain, universal setting, or cause for every earlier empty response.

## Offline checks

The probe suite checks the exact matrix and caps, retry accounting, response
and error privacy, frozen item/prompt lineage, source/credential ordering,
reasoning exclusion, strict formatting, refusal/tool calls, the dated alias
boundary, and default/probe workflow isolation. Its clock is frozen, so expiry
of the live v1 profile does not break standard workflow tests. The standard
shell body must retain its pre-change digest, and both standard Python modules
must retain their exact bytes. Existing observation and coverage suites run
alongside these controls. No unit test makes a live inference call.
