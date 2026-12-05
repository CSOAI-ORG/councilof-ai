# Reaction with two fresh observations over 32 and 48 steps

This follow-up to [the matched-attempt experiment](REACTION-OBSERVATION-ATTEMPTS-2026-11-27.md) isolated schedule timing when both observations arrive. It kept the pinned process oracle, neural weights and feature scaling from the original and evaluated 144 new seed groups, 288 trajectories per horizon across two simulator modes, and 115,200 transitions across five evaluated arms. The source and matching plan were frozen before running the comparison.

Each assisted arm made two attempts, received two fresh observations and did two additional actor forward passes per trajectory. For 48 steps the early arm checked steps 1 and 2, the evenly spaced arm checked steps 16 and 32, and the late arm checked steps 32 and 40, using the instrument's zero-based tick. The missing-observations control followed the even schedule, recorded both misses and reproduced the unassisted predictions exactly.

| Horizon and schedule | Full-trajectory MAE | Final-quarter MAE | Mean longest above-tolerance streak |
| --- | --- | --- | --- |
| 32 early | 0.07551 | 0.07910 | 18.92 |
| 32 even | 0.05636 | 0.03435 | 12.78 |
| 32 late | 0.06424 | 0.01770 | 16.16 |
| 48 early | 0.08673 | 0.09509 | 30.20 |
| 48 even | 0.06074 | 0.03073 | 20.32 |
| 48 late | 0.06723 | 0.01870 | 24.10 |

The primary paired 48-step comparison favoured even spacing. Even minus early MAE was −0.02599, with a stratified seed-group bootstrap interval of [−0.03055, −0.02164]. All three population cohorts had negative differences. Late checks had the lowest final-quarter MAE at both horizons, while even checks had the lowest full-trajectory MAE and the shortest mean longest error streak. The final-quarter comparisons are descriptive.

At 48 steps even spacing brought 190 predictions within tolerance at the refresh tick and moved one beyond it. The pre-refresh prediction was already within tolerance on 230 of 576 even refreshes. That count measures immediate error at the refresh opportunity. The refresh can still affect later predictions, so it takes a separate counterfactual to classify an intervention as unnecessary.

Both horizons extrapolate the actor's frozen time features and use exact simulated state receipts. A receiver trial should prespecify whether the objective is total error, terminal error or recovery before an externally timed decision, then record missed observations and interrupted correct behaviour. These simulator results leave production authority and GSPC scores untouched.

## Reproduce

```sh
python3 reaction_long_horizon.py --plan reaction-long-horizon-plan-20261130.json --out /tmp/reaction-long-repeat.json
```

The pinned plan names the oracle source, actor weights, schedule and resampling design. The Linux and M4 runs matched on all categorical and integer fields and the scenario-bank digests. The largest difference across 548 numeric fields was 2.78e-17 with NumPy 2.3.5 and 2.4.6 respectively. The [retained result](reaction-long-horizon-results-20261130.json) contains counts for every arm and tick.
