# Receiver example — selective evidence review

A portable, offline example of the existing Council of AI Agent Authority & Evidence Pilot. This is an archived public-data research example, **not a customer case, signed measurement capsule, live service, certification or independently accepted result**.

## Customer question

When a workflow produces uncertain or conflicting results, which extra observation is worth obtaining? The original experiment used 2,000 recorded handwritten characters, three training folds, one calibration fold and one held-out fold per repeat. It retained case predictions, estimated gains, selected views and outcomes. Under the same 400-extra-view budget, uncertainty-first beat the more complicated adaptive selector. This is a bounded demonstration of why an evidence service should report negative results and avoid unnecessary re-evaluation.

## Receiver instructions

Download these files at an exact Git revision. Obtain the expected evidence digest from a separately trusted source or accepted revision, not merely from the same untrusted bundle. Python 3 standard library only; offline.

```text
python3 receiver.py evidence.json --expected-sha256 d8446cea1934d1885788986c0109cf97b8c96614e871870673b79513114c71f0
```

The checker reconstructs both selection rules using retained confidence/gain data, checks identities and coverage, and recomputes correction/harm/error counts from the retained predictions. It does not reproduce model training, verify a production signature or establish underlying data truth. Compare with the original pinned experiment and its data source if you need that stronger check. A valid digest is byte identity, not scientific acceptance.

## Next step for a real organisation

Name one bounded workflow, authorised data source, existing evidence gap, reference outcome, review budget and receiving-party verifier. Agree a scope before data access or any charge. Compare full re-evaluation, selective review and a simple baseline; retain every error, missing observation and negative control. Deliver through the existing pilot and existing private intake. Receiver acceptance and settlement are separate. Free verification remains free.

Links: https://councilof.ai/pilots/agent-authority/ · https://councilof.ai/quickstart/ · https://councilof.ai/contact/?arm=council-membership&source=evidence

Dataset: Robert Duin, Multiple Features, UCI Machine Learning Repository (1998), https://doi.org/10.24432/C5HC70, CC BY 4.0. Derived predictions and reference labels only. No raw images, private data, or credentials.
