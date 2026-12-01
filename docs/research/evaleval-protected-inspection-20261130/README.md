# Protected-item inspection budgets

Stored GSPC binary result rows in the [pinned EvalEval dataset](https://huggingface.co/datasets/evaleval/EEE_datastore/tree/b7049f2953955fe1ef28f28a6b5729ce95180f7b/data/councilof-ai__gspc-peritem-rows) give a test bed for measuring how much a review can miss. A pair qualifies when the evaluation name, complete set of sample IDs and content hashes, and total correct count all match. A regression is a baseline-correct item that the candidate got wrong. Baseline and candidate order is lexical by sidecar path. Equal totals make the regression count symmetric under reversing the pair.

The replay verified 66 sidecars and read 4,509 binary rows across 13 exact evaluation item sets. Nine pairs tied on the total. Three of them lost previously correct answers. Reviewing one randomly chosen baseline-correct item detects a loss with probabilities from 47.6% to 84.6% on those three pairs.

| Items | Correct in each result | Regressions and gains each | Reviews to detect an actual loss with at least 95% probability | Reviews at the same probability if there were exactly one loss |
| --- | --- | --- | --- | --- |
| 32 | 21 | 10 | 5 | 20 |
| 33 | 13 | 11 | 2 | 13 |
| 35 | 17 | 12 | 3 | 17 |

For a uniform sample of `k` distinct items from `m` baseline-correct items with `d` regressions, the detection probability is one minus the ratio of `comb(m - d, k)` to `comb(m, k)`. The last column varies `d` to one while holding the original pool size fixed. It is a sensitivity calculation. These probabilities are conditional on the specified regressions and review procedure. The rows are a retrospective comparison of stored scores. They do not estimate prevalence in new runs or performance in a live system.

A prospective receiver trial should precommit the cases whose failures matter and inspect every case in that set when a single regression can change the decision. A sampled screen can decide which comparisons deserve more review. Its inspection budget and coverage belong in the evidence receipt.

## Reproduce

Run `python3 replay.py PATH_TO_CACHE`. The script checks a pinned inventory digest and the size and digest of every sidecar, reads the stored scores, and emits exact probability fractions. Compare the output with [results.json](results.json). A clean cache downloads only the pinned public inputs. A populated cache supports an offline replay. The result contains sidecar references and counts.
