# Score a blinded 20-case buyer pilot

The [Council pilot](https://councilof.ai/pilots/agent-authority/#pilot-plan) asks whether a team makes the right decision when supporting evidence changes. This optional offline Python tool lets a buyer commit to its reference answers before the operator sees them. The operator also commits to its results before the buyer reveals the reference. The buyer can then count false permissions, unnecessary holds, referrals and missing observations across the complete population.

## Operate the trial

1. The sponsor and operator agree a single shadow workflow, test version, evidence and decision policy, the twenty opaque case IDs, two incomplete-input cases, the existing manual baseline, and the acceptance thresholds. Decide which outcome each incomplete case should receive. The sponsor keeps its evidence and reference answers in its private environment. Supply the case inputs and IDs to the operator through the agreed private channel.
2. Give the reference file the role `expectations`. Use the sample JSON shape. Each case has one of three values: `ALLOW` (may proceed under the agreed policy), `HOLD` (should stop), or `REVIEW` (refer to the agreed reviewer). Run the first command below. The buyer keeps the file and the generated opening private and shares only the printed commitment in a dated record before the operator starts.
3. The operator records only decisions actually observed, using role `observations` and the same study ID. Omit a case if its decision never arrived. Run the second command, share the second commitment in a dated record, and retain the original bytes and opening. Only after both commitments have been fixed should the adjudicator receive the files and openings, under the pilot's data agreement.
4. On a private machine, enter both previously recorded digests and run the third command. Review the confusion matrix against the thresholds agreed at the start. Keep the original files and both dated receipts. This utility verifies byte commitments. People and systems responsible for the trial supply the timestamps, attest to who made each commitment and keep the answer key private.
5. Log review time and costs against the manual baseline. Obtain correction receipt and human acknowledgement from each designated recipient, then record the budget holder's decision to buy, revise or decline. Store these records under the existing pilot process. The comparison measures decision agreement only.

## Reproduce the synthetic example

Run in a fresh private directory containing the supplied files, with Python 3.9 or newer and its standard library. The opening files are created with exclusive access. On systems that lack POSIX mode enforcement, use the buyer's private file permissions. Obtain the values in the digest files from the recorded commitments in a real pilot.

```sh
python3 score.py seal expectations example-expected.json expected.opening > expected.digest
python3 score.py seal observations example-observed.json observed.opening > observed.digest
python3 score.py score example-expected.json expected.opening "$(cat expected.digest)" \
  example-observed.json observed.opening "$(cat observed.digest)" > result.json
diff example-result.json result.json
python3 -m unittest -v
```

The control deliberately yields 15 exact agreements among 20 expected cases. Two decisions allow an action the reference would stop or refer. One decision introduces an unnecessary hold, one introduces an unnecessary referral and one is missing. The confusion matrix also preserves differences between hold and review. The study identifier and every input in this folder are synthetic. Buyer identity, independent operation, timestamps, permission to act, delivery, acknowledgement, costs and purchase each need their own evidence. Keep real keys, openings, observations and customer records outside public repositories.
