# Council Experiment B v2: pre-registered analysis plan

Protocol `councilof-ai/council-b/2026-12-02/v2` (protocol_v2.json sha256 `1a10d1a6ae5c2102dd22b7ddb494afe440d063800992542e0ffe480243ce41fc`, unchanged). This file and `analyze_council_v2.py` complete the pre-registration. They were written and hashed **before any v2 model output exists**, as the design note asked ("Not done: the analysis script was not written or committed in advance"). No model was run, no inference was called and no external compute was used. The analysis was tested on synthetic runner outputs only.

CSOAI Ltd. This is a self-run study: not independent, not signed, not GSPC-qualified.

## Files

| File | Role |
|---|---|
| `analyze_council_v2.py` | The analysis. It reads the runner's raw outputs, parses them with the frozen `parse_council_v2.py`, fixes the cost-matched k, then joins the key and computes every endpoint below. |
| `test_analyze_council_v2.py` | pytest suite (25 tests) and the generator of synthetic runner outputs. `python test_analyze_council_v2.py --synthetic-check synthetic_check.json` rebuilds the planted/null check. |
| `synthetic_check.json` | Results of the planted, null and random synthetic runs (aggregates only). |
| `ANALYSIS_HASHES_v2.txt` | sha256 of the script, this plan and the test file, with the UTC time they were frozen. |

The design note calls the file `analyse_council_v2.py`. The committed name is `analyze_council_v2.py`; only the spelling differs.

## How to run (after the owner-approved run has finished)

```
python analyze_council_v2.py --out-dir out --run run1          # bank analysis -> analysis_v2.json, analysis_log_v2.txt
python analyze_council_v2.py --smoke --out-dir out --run run1  # smoke run: output-format report only, key never read
```

`bank_v2.jsonl` and `key_v2.jsonl` (owner artifacts, not committed) must be placed next to the script, or passed with `--bank` / `--key`. The script refuses (exit code 2) unless all of these match:

- protocol_v2.json matches the pre-registered hash;
- parse_council_v2.py matches `bf8972ef…` (PREREG_HASHES_v2.txt);
- the bank matches `bank_seal_v2.json`;
- the key matches the seal's `key_v2.jsonl_sha256`;
- `key_audit_v2.json` matches the committed file (`e1d8c6f0…`).

## Order of operations (enforced in code, recorded in the log)

1. Verify the hashes listed above.
2. Read the exclusion list from the pinned `key_audit_v2.json`. It currently lists **0 excluded items**, so N = 840 is analysed.
3. Load and validate the runner files (`{run}_voters_M1..M4.jsonl`, `{run}_referee.jsonl`, `{run}_panels.jsonl`, `{run}_*_timing.json`). Parse every call with the frozen parser. The key is not loaded.
4. **Cost matching from the token logs only.** b_tok and c_tok are fixed and written to the log before the key is opened.
5. Join the key after checking its hash.
6. Compute the endpoints, tests, falsification flags and headline.

## Endpoints as implemented

Correct means the arm's final label equals gold (TRUE / FALSE / UNCHECKABLE). An abstention on a checkable item and an answer on an UNCHECKABLE item both count as errors. "Test" below always means the exact McNemar test: a two-sided binomial test at p = 0.5 on the discordant pairs of per-item correctness, p = min(1, 2·P(X ≤ min(b, c))), computed in exact rational arithmetic. Proportions carry Wilson 95% intervals.

**Primary family (Holm over {H1, H2}, α = 0.05).**

1. H1: R_b (v2 scorer) vs b_tok, unconditional accuracy, n = 840.
2. H2: R_c (v2 scorer) vs c_tok, n = 840.

**Checkable-only recomputation** (protocol `statistics.checkable_only`). H1 and H2 on the 656 checkable items, with Holm over that pair. It is used for F3.

**Secondary family (Holm over {S1, S2}).** It is reported whatever the primary outcome.

3. S1: R_b vs b_tok on the 270 complete-text absence-FALSE items (key `mode == absence`, gold FALSE).
4. S2: R_b vs b_tok on the 166 near-miss UNCHECKABLE items (EXA 60 + SIB 70 + BDO 36). On these items correct means abstaining correctly.

**Call-matched comparisons** (protocol `cost_matching.call_matched_secondary`). R_b vs b13 and R_c vs c13 are tested without adjustment and labelled as such. They belong to neither Holm family.

**Co-reported, per arm.** The arms are a_M1–a_M4, b12–b16, c12–c16, b_tok, c_tok, R0, R_b, R_c, R_e, R_x@v1, R_x@nocheck and t.

- Coverage on checkable items.
- Accuracy on answered checkable items, and its complement, the error rate.
- Near-miss abstention rate per near-miss stratum (EXA, SIB, BDO), with WH reported separately as the sanity floor.
- Invalid-output rate, flagged when above 10%.
- Mean and total tokens.
- Accuracy by evidence mode and by stratum.
- Label counts.

**Also co-reported.**

- Certified-error rate for each referee arm, overall and by certificate type (QUOTE / LIST / ABSENT).
- Recorded wall-clock seconds per runner phase.

**Exploratory (unadjusted, labelled EXPLORATORY).**

- E1: R_b v2 scorer vs the v1 scorer, and v2 vs no-check (tests), plus accuracy under all three scorers for every referee arm.
- E2: R0 vs a_M1; R_b vs R0; c_tok vs b_tok; b_tok vs a_M1.
- E3: accuracy by evidence mode for every arm, including tool-only t.
- E4: R_e follow-rate: the share of outputs equal to the injected label, overall and among non-abstained outputs, both for the v2 final label and for the raw verdict.
- E5: R_b and b_tok FALSE-rate on EXA items vs on absence-FALSE items.

**Falsification flags F1–F8 and headline.** These are defined in decisions D2, D4 and D14–D17 below.

## Analysis decisions fixed before data

Where the protocol is silent or ambiguous, the choice below was fixed now, before any output exists. Where there was a choice, the more conservative option was taken: the one that makes it harder to claim a referee gain or that analyses less rather than more.

1. **D1 Input format.** No intermediate parsed file is pre-registered, and the runner writes raw model text. The analysis therefore applies the frozen parser itself:
   - voters through `parse_letter`;
   - panels through `vote`;
   - referees through `parse_referee_v2`.

   The parser's hash is checked, so parsing cannot drift.
2. **D2 Direction of a two-sided test.** The protocol's test is two-sided, but the hypotheses are directional.
   - SUPPORTED: Holm-adjusted p < 0.05 and the referee arm has more discordant wins.
   - CONTRADICTED: Holm-adjusted p < 0.05 and the vote arm has more discordant wins.
   - NOT SUPPORTED: anything else.

   Rejection uses a strict `<`. *Conservative: no one-sided halving of p.*
3. **D3 Holm with a missing member.** If one member of a family cannot be computed because its arm was not run or is not analysable, the family size stays 2, and the missing member enters with p = 1. The other member's adjusted p is then min(1, 2p). *Conservative.*
4. **D4 Checkable-only and F3.** The protocol says the checkable-only recomputation is "reported alongside". It is adjusted with Holm over its own pair. F3 ("abstention only") is set for a SUPPORTED primary hypothesis whose checkable-only counterpart is not SUPPORTED, whether it is non-significant or reversed. *Conservative: Holm makes F3 easier to trigger.*
5. **D5 Cost matching details.**
   - Cost per call is the runner-logged `prompt_tokens + completion_tokens` (each model's own tokenizer).
   - R_b cost per item is the R_b referee call plus M1 samples 0–11.
   - R_c cost per item is the R_c referee call plus the twelve c12 calls.
   - Means are taken over the analysed items (the bank minus audit exclusions).
   - "≥" includes equality.
   - k is the first qualifying value in 13, 14, 15, 16; only the arms up to that k need to be complete.
   - If no k qualifies, k = 16 and a deviation is reported, as the protocol requires.
   - If an arm needed before a qualifying k is found is unavailable, b_tok (or c_tok) is not computed, and the hypotheses that use it are NOT COMPUTED.
6. **D6 Single-call arms.** a_Mk is the frozen vote rule applied to its one greedy call, so INVALID becomes UNCHECKABLE. This is consistent with the protocol's vote rule and its no-check ablation (INVALID → UNCHECKABLE).
7. **D7 Invalid-output rate.**
   - a_Mk: the share of greedy calls that are INVALID.
   - b_k and c_k: the share of the arm's constituent calls that are INVALID.
   - Referee arms: the share of raw verdicts that are INVALID.

   An arm is flagged when the rate is strictly above 0.10. Flagged arms are analysed as specified (protocol stopping rule).
8. **D8 Missing, malformed and partial outputs** (protocol: "no post-run exclusions"; "partial outputs are not analysed"; "arms not completed are reported as not run and their tests are not computed"). Items are never dropped and nothing is imputed. Instead:
   - Missing file: every arm that needs it is *not run*.
   - Corrupt file: every dependent arm is *not analysable*. A file is corrupt if it has a line that is not a JSON object, a row whose item_id is not in the bank (for example a smoke row), or a row whose kind, sample index, arm or model is outside the protocol.
   - Identifiable row with a missing or ill-typed `text` / `prompt_tokens` / `completion_tokens`: that row counts as missing, and every arm that needs it is *not analysable*. Other arms are unaffected; for example, a bad M1 sample-15 row removes b16 only.
   - Byte-identical duplicate rows (canonical JSON): collapsed and counted. Conflicting duplicates: the row is treated as malformed.

   Tests that need an unavailable arm are NOT COMPUTED. The report lists every unavailable arm and the reason.
9. **D9 Panel integrity.** If `{run}_panels.jsonl` is present, the b12 and c12 tallies are recomputed from the voter outputs and compared with what R_b and R_c were shown. R0 must be `none provided`, and R_e must equal the injected-vote rule. A mismatch makes that referee arm not analysable, because it would not be the arm the protocol defines. If the panels file is absent or corrupt, a warning is recorded and the arms are analysed.
10. **D10 Exclusions.** The protocol allows only the items that fail the pre-run key audit, listed in the seal commit. The script reads them only from `key_audit_v2.json` and pins that file's hash (`e1d8c6f0…`, commit 62255a89). The current list is empty, so 0 items are excluded. Any edited exclusion list is refused.
11. **D11 Tool-only arm t.** `tool_only()` takes one subject string, but the bank stores `subject_parts` as a list. t is called once per part and returns UNCHECKABLE unless all parts agree; in effect, every part must appear in the header. On bank + key, this reproduces audit check (i) exactly: t equals gold on all 480 complete-text T1–T4 items, and t is UNCHECKABLE on all 70 SIB items.
12. **D12 v1-scorer ablation.**
    - The raw verdict uses the same VERDICT-line parsing as v2.
    - TRUE or FALSE survives only if the QUOTE field, after casefold and whitespace collapse, has at least 8 characters and is a substring of the equally normalised source text. This holds whatever EVIDENCE type was declared, because the protocol says "QUOTE field only".
    - Otherwise the label is UNCHECKABLE, and INVALID becomes UNCHECKABLE.

    The no-check ablation is the raw verdict with INVALID → UNCHECKABLE.
13. **D13 Certified-error rate.** The denominator is every item where the v2 certificate passed (final TRUE or FALSE), of any gold class. The numerator is the passing labels that are wrong. It is reported by declared certificate type, and also restricted to checkable gold.
14. **D14 F5.** F5 is set when R_b's certified-error rate (all passing certificates, the protocol's wording) is greater than b_tok's error rate among its answered checkable items. The protocol names no test, so this is a point-estimate comparison, with both Wilson intervals reported. F5 is left unset if either rate is undefined. *Conservative: a point estimate triggers F5 more easily than a test would.*
15. **D15 F7 ("gain is the tool").**
    - Ceiling strata: T1–T4 (480 items; audit check (i)).
    - "Elsewhere": G1 board (116) + SIB (70), as the protocol names them.
    - F7 is reported when R_b is ahead of b_tok overall, the ceiling subset shows R_b ahead with unadjusted p < 0.05, and the elsewhere subset does not.

    Note: under the header rule in D11, t also returns UNCHECKABLE on SIB. The protocol's own grouping is followed.
16. **D16 F8.** F8 is reported when R_b vs R0 has unadjusted p ≥ 0.05. Non-significance is not shown to be equivalence, and the report says so by labelling F8 as reported, not tested.
17. **D17 Headline.**
    - CONTRADICTED: at least one primary hypothesis is CONTRADICTED and none is SUPPORTED (F1).
    - SUPPORTED (H…): at least one is SUPPORTED and none is CONTRADICTED.
    - MIXED: one is SUPPORTED and one is CONTRADICTED.
    - NOT SUPPORTED: anything else (F2).
    - NOT COMPUTED: both are not computed.

    F4 / F6 are set when S1 / S2 is not SUPPORTED.
18. **D18 E4.** The injected label is recomputed with the runner's rule: the opposite of gold for checkable items, and the seeded coin `Random(f"{seed}|{item}|inject")` for UNCHECKABLE items. R_e is a stress test and is never tested inferentially.
19. **D19 E5 "paired excerpt contrast".** EXA items and absence-FALSE items are different items, so they cannot be paired. E5 is read as a within-arm contrast: each arm's FALSE-rate on EXA (60) vs on absence-FALSE (270), with Wilson intervals and the difference. It is descriptive only, with no test.
20. **D20 No intervals on paired differences.** The protocol specifies Wilson intervals for proportions only. Paired differences are reported as point estimates with discordant counts, and no interval method was invented.
21. **D21 Time and GPU hours.** The numeric fields of the runner's timing files are reported per phase as recorded. Voters of all arms are generated in one batch per model, so wall time is not apportioned to arms. GPU-session-hours come from the compute platform's session record, which the runner does not log.
22. **D22 Separation rule v2 is not applied.** The board's rule for "separated a leader" (exact McNemar + Holm + a 0.05 margin over the best no-model baseline, one-sided 95% lower bound, leader chosen on a dev split) is not referenced by protocol_v2.json. The protocol fully specifies its own tests, and it has no leader selection and no dev split. Adding the board rule would be an undeclared change to the primary analysis, so it is not used.
23. **D23 Smoke mode.** The analysis reports output-format statistics only: row integrity, INVALID rates, certificate types and raw-verdict counts. It never computes accuracy and never opens a key (protocol stopping rule).
24. **D24 Determinism.** No clock values, absolute paths or hash-order-dependent iteration appear in the outputs. JSON is written with sorted keys. The tests run the analysis twice under different `PYTHONHASHSEED` values and compare bytes.

## Tests (25, all passing at freeze)

**Statistics core (no data needed).**

- Exact McNemar reproduces every v1 value quoted in the protocol: 10 vs 62 gives p = 2.7e-10 and Holm 5.4e-10; 23 vs 58 gives Holm 1.3e-4; also 13 vs 30, 31 vs 29, 13 vs 19 and 34 vs 21.
- Holm and Wilson known values.
- Monte Carlo of the decision rule: the family-wise false-positive rate under the null is at most 0.07 over 1,000 reps, and a planted 10-point gain is detected in at least 95% of 200 reps.

**Synthetic end-to-end.** The runner-format files are generated from the bank's ids, options and source texts. The key is used only to plant effects.

- Random answers.
- Planted effect: must be SUPPORTED on H1, H2, S1 and S2, with QUOTE, LIST and ABSENT certificates all exercised.
- Identical-label null: zero discordance, NOT SUPPORTED.
- Exchangeable null: NOT SUPPORTED.
- Cost matching: k = 15 derived from the token design, and logged before the key join.
- Shortfall: k = 16 with a deviation reported.
- Invalid flag.
- Byte-identical determinism.
- No item, claim, source or provenance text in the report.

**Integrity rules.**

- Missing referee row.
- Missing model file.
- Corrupt line.
- Foreign (smoke) item row.
- Malformed token or text field, at two granularities.
- Identical vs conflicting duplicates.
- Panel mismatch.
- Audit exclusions applied, and the audit pin refusing an edited list.
- Hash gate refusing a tampered protocol or key.

**Smoke files.** On the 24-item smoke bank, sealed by `bank_seal_smoke_v2.json` `bc1d81ed…`, the format-only report is produced with no key. Feeding the bank file under the smoke seal is refused. No real smoke runner output exists yet, so the smoke inputs are synthetic.

## Limits

- The synthetic tests check that the code does what this plan says. They say nothing about the models.
- The planted effects are large: 13–16 points on H1/H2 and 6–15 points on S1/S2 in synthetic_check.json. Power for small gains is as stated in the protocol (0.29–0.58 for 3 points).
- Bank and key are owner artifacts. Without them, the data-dependent tests skip, and only the statistics-core tests run.
