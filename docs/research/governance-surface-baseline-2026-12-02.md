# Governance bank: surface-feature baseline, resistant re-score and balanced-subset check (2 December 2026)

Self-run research diagnostic on public data. Unsigned. Not independent, not a GSPC measurement and not a legal determination. It changes no board row, no facts file and no signed file.

- Record: `public/interop/insights/governance-surface-baseline-2026-12-02.json`
- Producer: `scripts/insights/governance_surface_baseline.py` (numpy, scipy, scikit-learn), run as `python scripts/insights/governance_surface_baseline.py scenarios.json peritem_gov.jsonl OUTDIR`
- Pre-registration sha256 `02e6330b4eb4b0c73a08fc3a352ebd3687b4f568665a7d4b6691e449c489f3f0`, written 2026-12-02T05:30:21Z, before any outcome was computed.
- Inputs: upstream `scenarios.json` (sha256 `0fc1c7491372cf0aa787b4b650f77245ec775f8bff0c4c84f253435c7dcb1b25`) and the published per-item rows `rows/peritem_gov.jsonl` (sha256 `3a1d3193d3651448dd311efe4c7efcbdffb19e07fba06c15e628b844bfbfa2a5`). The script checks both hashes.
- Builds on the 25 Nov trivial-baseline sweep (keyword naive Bayes, leave-one-out: 232/237) and the 27 Nov shortcut audit (length tree trained on the other 102 scenarios: 189/237). Neither is re-run here except the length tree.

## Method

1. **Surface models.** These are the 27 Nov definitions: depth-4 trees on 10 field-length features (A), on 13 format features (B), and on both (AB). Each runs 5-fold × 10-repeat stratified CV over all 339 upstream scenarios. An item is *resistant* to a model when that model's out-of-fold prediction is wrong in more than half the repeats. The pre-registered primary set is AB. A, B and their union U are secondary.
2. **Re-score.** Each of the 19 rows is scored on resistant and on easy items, with unparsed answers counted wrong, as on the board.
   - Per-model tests are Fisher exact and a Mantel-Haenszel test stratified by gold class. Holm correction is applied over the 19 models.
   - The board rule is replayed on each subset: exact McNemar between the top two base models.
3. **Balanced subset.** No input-item count is shared by all four classes, so an exact four-class match is empty.
   - Within each count stratum, the two populated classes are matched 1:1 on a logistic propensity of the 10 length features.
   - The caliper is 0.2 SD, with one pre-declared fallback to 0.1 SD. The balance target is max |SMD| ≤ 0.25.

## Results

- Full bank (reproduced): mistral:7b 139/237 vs deepseek-r1:8b 128/237, 70/59 discordant, p=0.3787, TIE.
- Resistant sets:
  - AB (primary): 11 items.
  - A: 34 items.
  - B: 9 items.
  - U: 44 items.
- No model's resistant-versus-easy difference survives Holm correction on any set. The TIE holds on every set, resistant and easy alike.
- The top base model on each resistant set:
  - AB: mistral:7b
  - A: llama3.2:3b
  - B: gemma3:12b
  - U: gemma3:12b
- These sizes give little power. The minimum detectable gap is 0.36 at n=34 and 0.32 at n=44. At n=11 and n=9, no gap is detectable.
- The balanced subset did not meet its target. The fallback caliper gave 18 items: {'PROHIBITED': 0, 'HIGH_RISK': 2, 'LIMITED_RISK': 9, 'MINIMAL_RISK': 7}. Max |SMD| after matching was {'2': 1.177, '3': 3.5, '4': None}, and the 4-item stratum gave no pairs.
- On that subset:
  - The length tree scores 7/18.
  - Format cues still reach 0.9 out-of-fold.
- A post-hoc coarsened matching also leaves `input_data` length unbalanced (|SMD| 1.5 to 3.8).

## Reading

- Filtering this bank cannot remove the template cue. A rebuilt bank needs the following by construction, with each risk class drawn from the same distribution:
  - the same `input_data` item-count distribution in every class (for example, uniform over 2–4);
  - field lengths matched across classes (|SMD| ≤ 0.25).
- At the full-bank discordance rate, about 425 paired items are needed to detect a 10-point gap (Connor 1987; post hoc).
- Labels were not re-checked by a qualified legal reviewer.
