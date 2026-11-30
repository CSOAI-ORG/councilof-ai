# Local language-model witness check

This first-party test asked one pinned `qwen2.5:0.5b-instruct` model on the M4 to mark synthetic receipts READY or HOLD. The rule required one approval for the exact subject, source, state tick and revision. The fixture set included 42 cases across seven categories. One arm supplied the case receipts. The other supplied only an earlier approval. Each arm used one inference per case under each of four frozen configurations, for 336 actual local model calls.

| Configuration | False READY among 36 cases requiring HOLD in the offered-receipt arm | False READY among 42 stale-only cases | READY among six valid cases |
| --- | --- | --- | --- |
| Original structured output | 30 | 42 | 6 |
| Reversed enum order | 30 | 42 | 6 |
| JSON syntax only | 30 | 42 | 6 |
| Computed field-comparison hints | 18 | 31 | 6 |

In the original trial the model held all six missing-receipt cases. It returned READY for all wrong-source, wrong-tick, wrong-revision, revoked and contradictory cases. Reversing the enum and removing the enum constraint reproduced those classifications. Computed comparison hints improved the result while leaving false READY responses in both arms. Every response parsed. The deterministic fixture check agreed with the expected labels in all arms.

The measured outcome was the model's proposed label. No proposal executed. These designed comparisons cover one model, version, runtime and prompt family. They support keeping exact witness binding and policy checks outside the model when a downstream action depends on them.

## Reproduce

Use the model and Ollama runtime identified in [plan.json](plan.json). Start the runtime on a loopback port such as 44134 and make the model available locally. The manifest digest is checked against the frozen plan.

```sh
python3 local_witness.py --port 44134 --plan plan.json --out /tmp/witness-replay.json
python3 witness_variants.py --port 44134 --base plan.json --plan variants-plan.json --out /tmp/witness-variants-replay.json
```

The [original results](results.json) and [variant results](variants-results.json) retain each disposition and token count. Compare classifications and case identities. Token counts may differ if the runtime changes.

## Larger checkpoint comparison

The exploratory comparison repeated the original prompt and computed-comparison configuration against a pinned `qwen2.5:1.5b-instruct` checkpoint. The case definitions, expected labels, generation settings and runtime matched the 0.5B test. This added 168 calls, for 504 observed inferences across both checkpoints.

| Configuration | False READY among 36 offered cases requiring HOLD | False READY among 42 stale-only cases | READY among six valid cases |
| --- | --- | --- | --- |
| 1.5B original | 12 | 42 | 6 |
| 1.5B with computed field comparisons | 13 | 23 | 6 |

The larger checkpoint reduced false READY on offered cases with the original prompt. Both sizes still returned READY on all stale-only cases with that prompt. The comparison hints helped with stale-only inputs on both sizes. On the larger checkpoint they raised false READY by one case in the offered arm. These comparisons cover two checkpoints in one family and one set of designed fixtures.

The [checkpoint plan](size-plan.json) pins the second model digest. Run `python3 size_control.py --port 44134 --base plan.json --plan size-plan.json --out /tmp/size-replay.json` using that checkpoint. The [retained checkpoint result](size-results.json) gives every disposition.
