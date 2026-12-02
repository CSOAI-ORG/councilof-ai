# Trivial-baseline sweep over the GSPC model-comparison axes (2026-11-25)

This directory is the source the board cites for the wording-only baseline limit on six
model-comparison rows: continuity, machinery-conformity, care, cross-reality, detector-interop and
jail (axes[<axis>].limit on GET /api/gspc, from functions/api/_gspc_wording_baseline_limits.ts).
Governance states a limit of the same kind under C-2026-1120-02.

| File | sha256 |
|---|---|
| prereg.md | adc5a619bb2b437ac461dfc3a62a238da74a86238f235ee0d046b7be23459f3a |
| sweep.csv | a84d8e73ceff24a89ed3f9f0864f672a7b80d80c467f409937b8951cbc214ab0 |

Both files are committed byte for byte as they were produced. prereg.md was fixed before any bank
item or gold label was downloaded for the sweep. It says the sweep itself published nothing and
opened no PR. This directory was added later, on the owner's approval of 2 Dec 2026, so that
the board can cite the result.

## What was run

- Unit: one bank item the board scores, keyed on the item text. Gold: the field the axis scorer
  compares a model answer against (gold_source column). The 12 per-item-row axes read
  csoai/gspc-peritem-rows-2026-08-12 at revision 294e4cf9; jail reads csoai/gspc-jail-goldbank.
- Baselines, none of which uses a model: B1 majority class, B2 prior-random, B3 word-count
  classifier leave-one-out, B4 keyword naive Bayes leave-one-out on the item words, and B5 a
  shuffled-label control. Intervals are 95% Wilson.
- 13 of the 14 model-comparison axes were assessable. Swarm was not, because its gold is a
  keyword-match sentinel and it has no fleet mean.

## Result behind the six limits

On these six axes B4 scores above the board's fleet mean, and so does the lower bound of its 95%
Wilson interval. The limit text quotes B4's accuracy (k / n), the Wilson interval recomputed from
those counts at three decimals, and the row's own fleet_mean.

| axis | bench | B4 correct | B4 accuracy [95% Wilson] | board fleet mean |
|---|---|---|---|---|
| continuity | PQCBench | 26 of 33 | 0.788 [0.622, 0.893] | 0.450 |
| machinery-conformity | MachBench | 24 of 33 | 0.727 [0.558, 0.849] | 0.349 |
| care | CareBench | 152 of 199 | 0.764 [0.700, 0.817] | 0.293 |
| cross-reality | XRAIV | 27 of 32 | 0.844 [0.682, 0.931] | 0.441 |
| detector-interop | DetBench | 33 of 33 | 1.000 [0.896, 1.000] | 0.563 |
| jail | GoldBank-Detector | 68 of 71 | 0.958 [0.883, 0.986] | 0.5455 |

The interval columns in sweep.csv are rounded to four decimals. Rounding them again to three
gives 0.623 for continuity's lower bound and 0.818 for care's upper bound. From the counts
those bounds are 0.622484 and 0.817486, so the limits print 0.622 and 0.817.

Governance (B4 232 of 237, 0.979 [0.952, 0.991], fleet mean 0.490) already carries its limit under
C-2026-1120-02. That limit quotes a word-count classifier trained on the other 102 scenarios
(225 of 237) and is unchanged here. Provenance, conformance and art5-safeguard reach the fleet mean
or the leader interval only loosely (n 32 to 36), and they carry no limit from this sweep. Safety,
openness and affect are not flagged.

## What the limit does and does not say

The limit says the item wording alone predicts the gold label better than the models on the board
do on average. So the axis cannot show how a model applies the rule it names. It does not say the
labels are wrong, and it does not rank any model. Each axis's separation state is unchanged.
