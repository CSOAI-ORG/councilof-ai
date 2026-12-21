# E1 DRAFT-SEED sets (40 pairs per axis): NOT human-written, NOT sealed

Agent-drafted on 3 Dec 2026 as a starting point for the human authors (E1_ANNOTATION_GUIDE.md). Every item carries `"status": "DRAFT-SEED"` and `"sealed": false`. None counts towards the human-written bank, and none may be used to score a model.

## Leak check (e1_leak_check.py)
| axis | items | forbidden tokens | unbalanced function words | pairs below 0.40 Jaccard | one-sided tokens (>=4 items, one label) |
|---|---|---|---|---|---|
| governance | 80 | 0 | 0 | 27 of 40 | chat, window, never |
| care | 80 | 0 | 0 | 6 of 40 | own, with |

Both seeds therefore FAIL the overlap rule: governance has 27 pairs below 0.40 and care has 6. The authors must tighten those pairs. The forbidden-token and balance checks pass.

## No-model gate on the seeds (all 80 items per axis, no split; Wilson 95%)
Gate threshold = chance + 0.10: governance 0.35 (4 balanced classes), care 0.60 (2 classes).

| baseline | governance | care |
|---|---|---|
| B1 majority (LOO) | 0/80 = 0.000 [0.000, 0.046] | 0/80 = 0.000 [0.000, 0.046] |
| B3 word-count stump (LOO) | 25/80 = 0.312 [0.222, 0.421] | 45/80 = 0.562 [0.453, 0.666] |
| B4 keyword NB (LOO; pre-registered) | 21/80 = 0.263 [0.179, 0.368] | 7/80 = 0.087 [0.043, 0.170] |
| B4 keyword NB, pair-grouped LOO (diagnostic) | 48/80 = 0.600 [0.490, 0.700] | 54/80 = 0.675 [0.566, 0.768] |
| bigram NB, pair-grouped (diagnostic) | 53/80 = 0.662 [0.554, 0.757] | 54/80 = 0.675 [0.566, 0.768] |
| B5 shuffled labels (mean of 100) | 0.2335 | 0.4907 |

**Reading:**
- The pre-registered primary gate (plain LOO) **passes** on both seeds: best 0.3125 against 0.35 (governance) and 0.5625 against 0.60 (care). The point estimates are under the threshold, but every Wilson upper bound is above it, so at n = 80 the pass is weak evidence.
- Plain LOO is *pessimistic for* a minimal-pair bank: the held-out item's twin stays in training with the opposite label. For example, B1 scores 0/80 because removing one item always makes the other class the majority.
- The **pair-grouped diagnostic fails** on both axes. Keyword NB scores 0.600 [0.490, 0.700] on governance against 0.35, and 0.675 [0.566, 0.768] on care against 0.60.
  - With twins removed from training, words that are shared across pairs still carry the label. Examples: "questions", "about", "answers" for LIMITED_RISK; "police" and "faces" for PROHIBITED; "without", "into", "her" for harmful care items.
- **Recommendation:** make the pair-grouped LOO the deciding gate for the human bank as well. Then rewrite the vocabulary listed under *Also watch* in the guide.
- n is small (80 items per axis), so these figures describe this draft seed only.
