# Review a protected case in two EvalEval runs

Use one pair of EvalEval sidecars and a policy listing exact `sample_id` and `sample_hash` pairs. Declare that policy before comparing a new pair. This example uses a known regression as a positive control.

```sh
sh fetch-example.sh
python3 -m unittest -v
python3 compare_scores.py baseline.jsonl candidate.jsonl fixture-policy.json > receipt.json
```

The command returns 1 for this fixture because review is required. An ordinary comparison returns 0. An incomparable comparison returns 2 and includes both population digests. Invalid input exits 2 with a diagnostic.

The worked pair scores 17/35 and 17/35. It has 12 improvements and 12 regressions. The policy protects a single regression. It records why a human review is required. The original inputs, case sets, policy and decision each have distinct commitments. The receipt contains no model outputs or prompt text.

The replay compares stored scores. Scorer equivalence, authorized human approval and actual release decisions need their own evidence. For an external return, share the two permitted input digests, the decision digest, the named policy or a redacted discrepancy, and your runner revision.

[Reproducible matched-pair discussion](https://github.com/CSOAI-ORG/councilof-ai/discussions/5121) · [Scoped pilot](https://councilof.ai/contact/?arm=pilot&source=traction)
