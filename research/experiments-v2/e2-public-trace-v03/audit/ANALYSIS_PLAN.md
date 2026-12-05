# E2 blinded audit: pre-registered analysis plan

**Status: DRAFT, pre-registered.** This plan is fixed by the commit that adds this folder to branch `research/e2-public-trace-v03-20261203`, before any auditor starts.

- The scoring code is `analyse_audit.py` in the same commit. Its tests are `test_analyse_audit.py`.
- Any change after the first audit sitting starts is a **deviation**. Each deviation is recorded with its date and reason in `DEVIATIONS.md` in this folder, and reported with the results.
- Measurement, not certification.

## 1. Question

How well do three public-trace-predicates 0.3.0 predicates match what a careful human visitor finds on the same 80 sites?

| sheet item | predicate | provision the predicate claims |
|---|---|---|
| `cvd` | `cra-13-cvd` | CRA Art 13(8) with Annex I Part II(5); Art 13(17) |
| `gdpr13` | `gdpr-13` | GDPR Art 13(1)(a) |
| `dpo` | `gdpr-37` | GDPR Art 37(7) |

The other three predicates (`gdpr-14`, `cra-13-support-period`, `cra-19-importer`) are out of scope for this audit.

## 2. Units and sets

- **Unit:** site x item. There are 80 sites in the E2 analysis set (`in_analysis_set == True` in the committed results), so 240 units.
- **Machine labels:** `outcome_strict` in `results/e2_results_v030_20261203.csv` (sha256 `89fee0c3…`). The canonical table and its hash are in ANSWER_KEY_COMMITMENT.md; `analyse_audit.py` stops if either hash differs.

| machine label | treated as |
|---|---|
| `DETECTED` | positive |
| `NOT_DETECTED_BY_METHOD` | negative |
| `UNREACHABLE`, `BLOCKED` | machine-unobserved |

- **Human labels:** each auditor gives `FOUND`, `NOT_FOUND`, `UNREACHABLE` or `BLOCKED` under AUDIT_PROTOCOL.md. Only `FOUND` and `NOT_FOUND` count as observed.

## 3. Human consensus

| the two auditors | consensus |
|---|---|
| both observed, same label | that label |
| both observed, different labels | **disagreement**, adjudicated (section 4) |
| only one observed | **single-reader**, adjudicated (section 4) |
| neither observed | `HUMAN_UNOBSERVED`, not adjudicated |

## 4. Adjudication rule (decided now)

**Primary rule: a third reader.**
- The third reader is a third person who has not seen any E2 machine output, signs the same independence statement, and follows the same protocol (click limit, at most 5 minutes per item).
- They work from `adjudication_worklist.csv`. It shows the site, the item, and the two labels with their evidence URLs and quotes. It has **no machine labels**, does not say which auditor gave which label, and the reader order is shuffled per row (seed 20261206).
- The third reader revisits the site and records `final_label`:
  - `FOUND`, `NOT_FOUND`;
  - `UNREACHABLE` or `BLOCKED` (then the unit is human-unobserved);
  - or `UNRESOLVED`.
- They also record `method` = `THIRD_READER`, plus `adjudicator_id` and a note.

**Fallback: the two auditors confer.**
- This applies only if no third reader has been assigned within 14 days of the second sheet being handed in.
- The two auditors meet once, still blind to machine output, and agree each worklist row with `method` = `CONFER`.
- Rows they cannot agree on are `UNRESOLVED`.

**`UNRESOLVED` rows** are excluded from the primary counts. They then enter the worst-case decision check (section 7).

## 5. Order of work (separation of stages)

1. Both auditors hand in their sheets.
2. **Stage 1.** The analyst runs stage 1 (`analyse_audit.py` without `--adjudication`). It validates the sheets, writes the agreement statistics and the worklist, and **does not compute any machine-vs-human number**.
3. Only the worklist goes to the adjudicator.
4. **Stage 2.** After adjudication, the analyst runs stage 2 once, with `--adjudication`. That run's outputs are the results.
5. Re-running stage 2 is allowed only to fix a reported error, and each re-run is logged in DEVIATIONS.md.

`--provisional` (metrics with unadjudicated rows left UNRESOLVED) is for testing and for an interim report explicitly marked PROVISIONAL. It is never used for the decision.

## 6. Primary metrics (per predicate, on units that both the machine and the consensus observed)

- **Precision** = TP / (TP + FP)
- **Recall** = TP / (TP + FN)

Here TP is machine DETECTED with consensus FOUND; FP is machine DETECTED with consensus NOT_FOUND; FN is machine NOT_DETECTED_BY_METHOD with consensus FOUND; TN is both negative.

- **Confidence intervals:** Wilson score 95%, z = 1.959964, for both.
- **Also reported:** the FN-rate upper bound (1 − lower bound of recall), and the full 4 x 4 cross-tabulation (machine label x consensus label) in `crosstab.csv`.

**Inter-auditor agreement**, per item, on units both auditors observed:
- Cohen's kappa, with a percentile bootstrap 95% CI. The bootstrap resamples sites with replacement, B = 10 000, seed 20261205; resamples with undefined kappa are dropped and counted.
- Raw percent agreement and PABAK (2·p_o − 1), because the prevalence is skewed.
- The counts of disagreements and single-reader units.

Agreement is reported and does not enter the decision rule. If an item's kappa point estimate is below 0.60, the report flags its human reference as weak.

## 7. Decision rule (binding)

A predicate **may bind** (be used as evidence on the board) only if both conditions hold:

1. Wilson 95% **lower bound of precision ≥ 0.80**, and
2. **recall point estimate ≥ 0.70**,

on this set.

**Both conditions must hold twice:**
- (a) in the primary analysis, and
- (b) in a worst-case check, where every UNRESOLVED unit is scored against the machine. An UNRESOLVED unit with machine DETECTED counts as FP; one with machine NOT_DETECTED_BY_METHOD counts as FN.

Undefined precision or recall (zero denominator) means **does not bind**.

Check (b) is a conservative addition to the owner's rule. It matters only if adjudication leaves UNRESOLVED units. The owner may strike it before the first audit sitting; after that it stands.

**What the rule implies on this set.** The method made 17 (`cra-13-cvd`), 23 (`gdpr-13`) and 24 (`gdpr-37`) DETECTED calls. The Wilson lower bound for x/n reaches 0.80 only at:

| n (DETECTED and human-observed) | smallest x with lower bound ≥ 0.80 | lower bound at x = n |
|---|---|---|
| 15 | none | 0.796 |
| 17 | 17 | 0.816 |
| 20 | 20 | 0.839 |
| 23 | 23 | 0.857 |
| 24 | 24 | 0.862 |
| 25 | 24 | 0.867 |

So each predicate needs **zero false positives** among its human-observed detections.
- `cra-13-cvd` also needs at least 17 of its 17 detections to be human-observed. In practice, a single DETECTED site that both auditors cannot observe stops it from binding.
- For `gdpr-13` and `gdpr-37`, at least 17 detections must be observed, all true.

## 8. Unobserved units (reported separately, never imputed)

For each predicate, the report gives three counts:
- machine-unobserved (UNREACHABLE or BLOCKED in `outcome_strict`);
- human-unobserved, among machine-observed units;
- UNRESOLVED.

Units unobserved by both appear in the cross-tabulation (machine UNREACHABLE/BLOCKED x `HUMAN_UNOBSERVED`).

None of them enters precision or recall. The cross-tabulation shows where they fall.

## 9. Secondary and exploratory analyses (reported, never used for the decision)

- **S1 (gdpr-13):** only `IN_NOTICE` controller details count; `LINKED_FROM_NOTICE` is recoded to NOT_FOUND per auditor before consensus.
- **S2 (gdpr-13):** `FORM_ONLY` counts as a contact; the NOT_FOUND label is recoded to FOUND.
- **S3:** machine BLOCKED taken from the as-run broad label (`outcome_asrun_broad`) instead of `outcome_strict`.
- **S4 (recall in fetched scope):** recall restricted to consensus-FOUND units for which a FOUND auditor's evidence URL is one of the URLs the method fetched. The URLs come from `results/e2_fetch_index_20261203.csv`, normalised by dropping scheme, `www.`, fragment and trailing slash. This separates misses outside the method's discovery from misses on pages it did read.
- **S5 (cra-13-cvd):** an expired security.txt as the only route is recoded to NOT_FOUND.
- For S1, S2 and S5, a unit that still needs adjudication after recoding takes its primary adjudicated label.
- **Per stratum** (A_large, B_sme, C_oss_nonprofit): counts and metrics, descriptive only, given the small n.
- **Continuity with the original E2 targets:** the gdpr-13 FN-rate upper bound ≤ 0.30, and the precision lower bound ≥ 0.80 for gdpr-13 and gdpr-37, read off the primary table.
- **Evidence pointers (exploratory):** among TP, the share where the machine `evidence_url` equals an auditor's evidence URL after normalisation.
- **Effort:** total and median minutes per auditor.

## 10. Data rules

- A sheet that fails validation is returned to its auditor for completion of the missing fields only. A label already given is not changed.
- Validation fails on any of these:
  - a missing or duplicate site;
  - an empty label on a reachable site;
  - FOUND without an evidence URL;
  - CVD FOUND without `cvd_route`;
  - gdpr-13 FOUND without an EMAIL, POSTAL or PHONE contact, or without `gdpr13_where`;
  - the same auditor id on both sheets.
- An email address left in a quote is a warning. It is redacted before the filled sheets are committed anywhere.
- Filled sheets are committed only with emails and personal names redacted, and only after the owner approves. The committed results are the record.

## 11. Limits stated in advance

- **The audit is later than the machine run.** The machine fetched on 2026-12-03, 05:46–05:51Z, from the owner's M4; the audits are later and from other networks. Sites change.
  - A disagreement may come from a change made between the two visits. No post-hoc correction is made for it; S4 and the cross-tabulation help in reading such cases.
- **The human reference is "findable by an ordinary visitor within 3 clicks".** It is not legal compliance, and it is not every page a site holds.
- **The method's own reach was smaller.** It used one-hop discovery, a limited number of candidate pages, and security.txt. Low recall is therefore expected and is what this audit is meant to measure.
- **Blinding rests on the auditors' signed statements.** The machine labels are on a public branch.
- **Stratum C sites have no organisation name on the sheets,** because the frozen list has none. An auditor can therefore tell a stratum C site from the empty field, which the site itself shows anyway.
- **n is small:** at most 80 units per predicate, and fewer DETECTED. The intervals will be wide.
