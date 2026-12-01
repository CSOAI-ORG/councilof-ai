#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare fixed schedules at equal fresh-observation budgets on longer trajectories."""
import argparse
import json
from pathlib import Path
import tempfile

import numpy as np

import reaction_observation_attempts as attempts

HORIZONS = (32, 48)
STRATEGIES = ("early", "even", "late")
COHORTS = tuple(
    (domain, low, high, 125000 + 1000 * index, 48)
    for index, (domain, low, high) in enumerate(attempts.prior.continual.REGIMES)
)
BUDGET = 2
BOOTSTRAP_SEED = 742311
BOOTSTRAP_REPS = 4000


def placement(horizon, strategy):
    if strategy == "early":
        return attempts.schedule(horizon, BUDGET, "early")
    if strategy == "even":
        return attempts.schedule(horizon, BUDGET, "even")
    return [2 * horizon // 3, 5 * horizon // 6]


def plan():
    return {
        "schema": "reaction-fresh-witness-long-horizon/1",
        "source_sha256": attempts.sha(Path(__file__).read_bytes()),
        "attempt_instrument_sha256": attempts.sha(Path(attempts.__file__).read_bytes()),
        "prior_instrument_sha256": attempts.sha(Path(attempts.prior.__file__).read_bytes()),
        "oracle_revision": attempts.prior.fresh.PIN,
        "model_sha256": attempts.prior.lab.PINS["weights.json"],
        "cohorts": COHORTS,
        "horizons": HORIZONS,
        "attempts_and_fresh_observations_per_assisted_trajectory": BUDGET,
        "schedules": {
            str(horizon): {arm: placement(horizon, arm) for arm in STRATEGIES}
            for horizon in HORIZONS
        },
        "feature_scale": "Frozen /8 time and expiry features. Both horizons extrapolate.",
        "primary": "48-step even minus early full-trajectory MAE at two fresh observations each",
        "secondary": "All other contrasts are descriptive. Report last-quarter MAE and full-trajectory error streaks.",
        "negative_control": "Same even schedule with both observations missing. Its predictions must match unassisted.",
        "bootstrap": {"unit": "paired seed group, both simulator modes retained", "strata": "population cohort",
                      "seed": BOOTSTRAP_SEED, "repetitions": BOOTSTRAP_REPS},
        "error_cutoff": attempts.ERROR_CUTOFF,
    }


def paired_effect(first, second):
    group_sizes = [cohort[4] for cohort in COHORTS]
    group_count = sum(group_sizes)
    delta = (first - second).reshape(group_count, -1).mean(axis=1)
    strata = np.split(delta, np.cumsum(group_sizes)[:-1])
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    boot = sum(rng.choice(values, (BOOTSTRAP_REPS, len(values))).sum(axis=1) for values in strata)
    return {
        "difference": float(delta.mean()),
        "bootstrap95": np.quantile(boot / group_count, [0.025, 0.975]).tolist(),
        "population_differences": {cohort[0]: float(values.mean()) for cohort, values in zip(COHORTS, strata)},
    }


def run(frozen_plan):
    expected = attempts.prior.canon(plan())
    if frozen_plan.read_bytes() != expected:
        raise ValueError("Plan bytes do not match this instrument")
    model = json.loads(attempts.prior.lab.get("weights.json"))
    mean, scale = np.asarray(model["scaler_mean"]), np.asarray(model["scaler_scale"])
    actor = model["ensemble"][0]

    def predict(features):
        lab = attempts.prior.lab
        return lab.constrain(lab.layers((features - mean) / scale, actor)[1], features)

    reports = {}
    original_cohorts = attempts.COHORTS
    attempts.COHORTS = COHORTS
    try:
        with tempfile.TemporaryDirectory(prefix="reaction-long-oracle-") as tmp:
            simulate = attempts.prior.fresh.install_oracle(Path(tmp))
            for horizon in HORIZONS:
                inputs, targets, witnesses = attempts.bank(simulate, horizon)
                banks = [inputs.tolist(), targets.tolist(), witnesses.tolist()]
                errors, reports[horizon] = {}, {}
                comparison = reports[horizon]
                anchors = {"unassisted": ((), "fresh"), "missing_even": (placement(horizon, "even"), "missing")}
                anchors.update({arm: (placement(horizon, arm), "fresh") for arm in STRATEGIES})
                summaries = {}
                for arm, (checkpoints, profile) in anchors.items():
                    outcome, summary = attempts.rollout(inputs, targets, witnesses, predict, checkpoints, profile)
                    if arm in STRATEGIES:
                        assert summary["applied"] == summary["attempts"] == BUDGET * len(inputs)
                        assert summary["actor_forward_passes"] == outcome.size + BUDGET * len(inputs)
                    errors[arm] = outcome
                    summary["last_quarter_mae"] = float(outcome[:, 3 * horizon // 4:].mean())
                    summaries[arm] = summary
                np.testing.assert_array_equal(errors["missing_even"], errors["unassisted"])
                comparison.update(
                    trajectories=len(inputs), transitions_per_arm=int(errors["unassisted"].size),
                    bank_sha256=attempts.sha(attempts.prior.canon(banks)), arms=summaries,
                    even_minus_early=paired_effect(errors["even"], errors["early"]),
                    late_minus_even=paired_effect(errors["late"], errors["even"]),
                )
    finally:
        attempts.COHORTS = original_cohorts
    return {"plan_sha256": attempts.sha(expected), "numpy": np.__version__, "horizons": reports,
            "scope": "Pinned synthetic process oracle, unchanged frozen neural actor, first-party replay"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    arguments = parser.parse_args()
    if arguments.out is None:
        with arguments.plan.open("xb") as stream:
            stream.write(attempts.prior.canon(plan()))
    else:
        result = run(arguments.plan)
        with arguments.out.open("xb") as stream:
            stream.write(attempts.prior.canon(result))
