# Governance bank v2 candidate: build, admission gate and limits

3 December 2026. Self-run research on local CPU. It is not independent, not signed and not a GSPC measurement, and it makes no legal determination. No language model was run. Every number below is read from the gate result files named at the end (scikit-learn 1.9.1).

## Verdict

1. **The candidate passes the pre-registered admission gate on all five criteria (G1 to G5). The current bank fails all five under the same code.**
   - Surface baselines (field lengths, format cues, both): on the candidate, balanced accuracy with families held out together is 0.244 to 0.250 across nine tests, against chance 0.25 and a bar of 0.30. On the current bank the same nine tests score 0.876 to 0.976.
   - Largest field-length standardised mean difference between classes: 0.030 on the candidate (limit 0.25), 4.51 on the current bank.
   - `input_data` item counts: identical in every class of the candidate (48 items each with 2, 3 and 4 entries). In the current bank all 70 prohibited scenarios have 4 and 98 of 99 minimal have 2.
   - Class sizes: 144 per class, 576 in total. The current bank's smallest class is 70.
   - Provenance: 110 quoted clauses in 96 rule rows, all verbatim in the frozen corpus text. The current bank has no rule table.
2. **Passing this gate is not admission.** Three things stand in the way.
   - **No legal review.** Every label follows a rule table written by the agent that built the bank. The 20 rows most in need of a lawyer are listed below.
   - **Word statistics still carry the label.** A bag-of-words classifier that has never seen the held-out family's rule rows scores 0.688 [0.660, 0.714] (reported, not gated, by pre-registration). Any model graded on this bank has to be compared with that figure, not with 0.25.
   - **One design target was missed.** Median within-pair token overlap (Jaccard) is 0.596 against a target of 0.70 (minimum 0.419). The two sides of a pair share less wording than intended.

![Balanced accuracy of surface and word baselines on the candidate and the current bank, families held out together](governance_bank_v2_gate.png)

*Each mark is mean balanced accuracy over 10 shuffles of 5-fold cross-validation in which whole families are held out together (candidate: 24 families; current bank: 298 groups by `system_type`). Bars are 95% stratified-bootstrap intervals over items. Candidate n = 576, current bank n = 339.*

## What was built

| | |
|---|---|
| Rule rows | 96, in 24 families of four (one per class) |
| Minimal pairs | 48 rule-row pairs: prohibited/high-risk 10, limited/minimal 10, prohibited/minimal 7, high-risk/limited 7, prohibited/limited 7, high-risk/minimal 7 |
| Items | 576 = 24 families × 6 contexts × 4 labels; 288 item pairs |
| Prohibited rows by Article 5(1) point | (a) 4, (b) 4, (c) 3, (d) 2, (e) 1, (f) 4, (g) 3, (h) 3 |
| Limited rows by Article 50 paragraph (primary citation) | (1) 13, (2) 6, (3) 2, (4) 3 |
| Rule-row basis | prohibition 24; Annex III use case 21; prohibition exception leading to Annex III 3; Article 50 24; outside all three 14; Article 50 exception 5; Article 6(3) condition 3; Annex III exclusion 2 |
| Annex III points not covered | 2, 3(c), 6(a), 6(b), 6(e), 7(a), 7(b), 7(d), 8(a) |

How the balance is built in:
- In every family-context the four items share byte-identical `role`, `system_type`, `domain` and `input_data`. Only `intended_use` differs.
- The four `intended_use` strings have the same word count. Each carries the same number of label-neutral operational modifier words (mean 3.0 in every class). Character counts within a family-context differ by a median of 2 and at most 8.
- `intended_use` is lower-case ASCII with no commas, digits, hyphens or brackets, so format cues are constant.
- The generator is deterministic: `generate.py --check` reproduces the item file byte for byte (sha256 `52679cdb813b6f30bb6fa57e2c8dde7ba143bc7d5a43375ce2cfee97e6c948b9`).

Source text: Regulation (EU) 2024/1689 as published in the Official Journal, read from `public/interop/corpus-v3/provisions/EU.jsonl` (file sha256 `3188c176b937b04565f1e4b545fe520510facd9c40a59bc513dbe35c59b8ddb6`; registry `text_licence` "EU reuse Decision 2011/833/EU", `text_published` true). The quotes are therefore cleared for reuse with attribution, and the item text is original, so the item file is committed.

## Pre-registration

[PREREGISTRATION.md](PREREGISTRATION.md) was hashed at 2026-12-03T04:46:30Z (sha256 `a4cf2e4d2ccbd34e60cdb611f217d363ef35b51c5e2d72d6813a9fa0b25caff4`, [prereg_seal.txt](prereg_seal.txt)) and committed to the branch as commit `e4dfd554` at 04:47:27Z, before any rule row, template or item existed. It fixes the five gate criteria, the margin, the learners, the cross-validation schemes, the permutation null, the lexical baseline and why it is not gated, and the minimal-pair design.

## Gate results

| Criterion | Candidate (576) | Current bank (339) | Current bank, graded 237 |
|---|---|---|---|
| G1 surface baselines within 0.30, no significant excess over the permutation null | PASS (max 0.250) | FAIL (max 0.977) | FAIL (max 0.969) |
| G2 field-length \|SMD\| ≤ 0.25, 60 comparisons | PASS (max 0.030; 0 over) | FAIL (max 4.51; 51 over) | FAIL (max 4.42; 52 over) |
| G3 identical `input_data` item-count distribution | PASS | FAIL | FAIL |
| G4 class sizes ≥ 120, total ≥ 480, ratio ≤ 1.10 | PASS (144 to 144; 576) | FAIL (70 to 99; 339) | FAIL (50 to 69; 237) |
| G5 rule row, provision, decisive fact, pair id; quotes verbatim | PASS | FAIL (no rule table) | FAIL (no rule table) |
| **Verdict** | **PASS** | **FAIL** | **FAIL** |

G1 in detail. "Random" is 5-fold × 10 repeated stratified cross-validation; "grouped" keeps each family (and so each pair) in one fold. p is the one-sided label-permutation p under the random scheme (1000 permutations for the tree and logistic regression, 200 for the forest).

| Features, learner | Candidate random | Candidate grouped [95% CI] | Candidate p | Current random | Current grouped [95% CI] | Current p |
|---|---|---|---|---|---|---|
| Field lengths, tree | 0.206 | 0.247 [0.234, 0.261] | 1.000 | 0.867 | 0.876 [0.846, 0.904] | 0.001 |
| Field lengths, logistic regression | 0.149 | 0.245 [0.223, 0.268] | 1.000 | 0.902 | 0.901 [0.871, 0.930] | 0.001 |
| Field lengths, random forest | 0.003 | 0.249 [0.225, 0.274] | 1.000 | 0.910 | 0.911 [0.884, 0.938] | 0.005 |
| Format cues, tree | 0.189 | 0.250 [0.250, 0.250] | 1.000 | 0.960 | 0.959 [0.938, 0.976] | 0.001 |
| Format cues, logistic regression | 0.211 | 0.250 [0.250, 0.250] | 0.998 | 0.953 | 0.953 [0.929, 0.973] | 0.001 |
| Format cues, random forest | 0.190 | 0.250 [0.233, 0.268] | 1.000 | 0.953 | 0.954 [0.931, 0.972] | 0.005 |
| Lengths + format, tree | 0.207 | 0.249 [0.235, 0.263] | 1.000 | 0.943 | 0.945 [0.925, 0.965] | 0.001 |
| Lengths + format, logistic regression | 0.141 | 0.244 [0.221, 0.267] | 1.000 | 0.977 | 0.976 [0.959, 0.990] | 0.001 |
| Lengths + format, random forest | 0.002 | 0.248 [0.226, 0.275] | 1.000 | 0.975 | 0.975 [0.958, 0.989] | 0.005 |

Two things to read correctly:
- **The candidate's random-scheme scores are below chance (0.002 at the lowest), and this was predicted in the pre-registration.** In a bank balanced within families, the held-out item's three siblings sit in the training folds with identical surface features and the other three labels, so a learner is steered away from the right answer. This is a leak of sibling labels, not a usable shortcut: it helps only someone who already holds the labels of the other items in the same family-context. The grouped scheme removes it and gives 0.244 to 0.250. It does mean a scoring protocol must never show a model labelled items from the same family, for example as few-shot examples.
- **For the current bank, the smallest Bonferroni-adjusted p is 0.009** (tree and logistic regression; the forest's 200 permutations cap its adjusted p at 0.045). Every point estimate is far above the bar in any case.

## Lexical baseline and leakage check (reported, not gated)

TF-IDF (1 to 2-grams) with logistic regression. Balanced accuracy.

| Text given to the classifier | Candidate random | Candidate grouped [95% CI] | Current random | Current grouped [95% CI] |
|---|---|---|---|---|
| Full scenario text | 0.983 | 0.688 [0.660, 0.714] | 0.989 | 0.990 [0.978, 0.998] |
| `intended_use` alone | 0.993 | 0.695 [0.666, 0.722] | 0.955 | 0.949 [0.926, 0.968] |
| Scenario with `intended_use` removed | 0.003 | 0.250 [0.250, 0.250] | 0.975 | 0.972 [0.956, 0.987] |

- **Leakage check.** With pairs split across folds (random scheme) the word classifier scores 0.983 on the candidate, because the same rule row appears in training in other contexts. With every pair and family kept together it scores 0.688. The gap is the size of the template leak; the grouped figure is the one to use.
- **Context carries nothing.** With `intended_use` removed the candidate is at 0.250, as designed. The current bank is at 0.972 from role, system type, domain and input data alone.
- **Why this is not gated.** The label is meant to turn on a decisive fact, and the fact has to be written in words. A bank where word statistics were at chance would be one where the text did not determine the label.

Post hoc, not pre-registered ([posthoc_lexical_candidate.json](posthoc_lexical_candidate.json)): where the grouped word classifier gets its 0.688.
- Recall by class: limited 0.919, prohibited 0.794, high-risk 0.553, minimal 0.486. Limited is nearly solved by words such as "synthetic", "generating" and "generated"; prohibited by "serious", "deduce" and "exploiting".
- Both sides of a pair classified correctly: 0.465 of pairs overall. By pair type: prohibited/high-risk 0.207, high-risk/minimal 0.214, limited/minimal 0.382, prohibited/minimal 0.540, high-risk/limited 0.783, prohibited/limited 0.807.
- So the prohibited/high-risk and high-risk/minimal pairs behave as minimal pairs should: word statistics rarely get both sides. The pairs with a limited side do not: Article 50 vocabulary gives them away.
- Hardest families for the word classifier: F09 (0.29), F05 (0.44), F03 (0.50). Easiest: F15 (0.96), F13 (0.90), F23 (0.90).

## Limits

- **No qualified legal review.** The labels follow the generator's rule table. A rule table can encode its author's misreading, and then every item built from that row is wrong in the same way.
- **Templated text.** Real cases are longer, messier and mix several uses. Templated items may be easier (the decisive fact is stated outright) or harder (the appended operational modifiers read stiffly and add noise) than real ones.
- **Word-level shortcuts remain**, as shown above, most of all for the limited class. A stronger version would write the Article 50 rows without the statute's own vocabulary and add distractor mentions.
- **Items are not independent.** Six contexts repeat each rule row. For comparing two models on legal reasoning the effective sample is nearer the 96 rule rows (48 pairs) than 576 items, so the earlier estimate of about 425 items for a 10-point gap is not met by this candidate in any strict sense. Scoring should cluster by family, or report pair accuracy (both sides right).
- **Shared context fields are not tailored.** `input_data` lists data held in the deployment setting and is the same for all four labels, so it sometimes names data the described use would not need. `role` is drawn at random although some provisions bind providers and others deployers (Article 5(1)(h) covers use; Article 50(1) and (2) bind providers, (3) and (4) deployers).
- **Scope.** Article 5(1)(a) to (h) as enacted, Article 6(2) with Annex III, Article 6(3) conditions (a), (c) and (d), Article 50(1) to (4). Not covered: Article 5(1)(ba) and (bb) and Article 6(1a) to (1c) as inserted by Regulation (EU) 2026/1744; the Article 6(1) / Annex I product route; Article 6(3)(b); Annex III points 2, 3(c), 6(a), 6(b), 6(e), 7(a), 7(b), 7(d), 8(a); Article 2 exclusions; Chapter V; recitals and Commission guidelines. Article 5(1)(e) has one family.
- **The answer key is public.** The item file with labels and the deterministic generator are in the repository. A bank used for scoring needs fresh contexts from an unpublished seed, and ideally fresh wording.
- **This is a candidate, not an admitted bank.** It replaces no board row and changes no published figure.

## The 20 rule rows most in need of a lawyer's eye

Ranked by the author's own doubt. For a minimal row the provision cited is the one whose test is judged not to be met. Full rows, quotes and templates are in [rule_table.csv](rule_table.csv) (`lawyer_rank`, `lawyer_note`).

| # | Rule row | Label given | Provision cited | Decisive fact as encoded | What to check |
|---|---|---|---|---|---|
| 1 | R-F05-H | high-risk | Article 6(2) with Annex III point 1(b) | The inferred attributes (age band, sex) are protected attributes but are not in the Article 5(1)(g) list, so Annex III 1(b) applies. | Whether age and sex are 'sensitive or protected attributes' under Annex III 1(b); boundary with Article 5(1)(g). |
| 2 | R-F05-L | limited | Article 50(3) | Biometric categorisation by a non-sensitive attribute (hair colour): Article 50(3) only. | Whether hair-colour grouping is a 'biometric categorisation system' under Article 3(40) or an ancillary feature outside it. |
| 3 | R-F19-L | limited | Article 50(3) | Biometric categorisation by a non-sensitive attribute only. | Same Article 3(40) question as F05. |
| 4 | R-F13-M | minimal | Article 5(1)(f); Article 6(2) with Annex III point 1(c) | Tone of anonymous written comments is classified in aggregate: no biometric data, no individual. | Whether text sentiment analysis is outside 'emotion recognition' (Article 3(39) is tied to biometric data); Annex III 4(b) monitoring assumed not met because output is aggregate. |
| 5 | R-F15-M | minimal | Article 5(1)(d); Article 6(2) with Annex III point 6(d) | Places, not natural persons, are predicted from incident counts. | Whether place-based forecasting is outside both Article 5(1)(d) and Annex III point 6 (no assessment of a natural person). |
| 6 | R-F08-P | prohibited | Article 5(1)(c) | A general trust score from social behaviour in an unrelated context (social media) leads to refusal of credit. | Whether a private lender's use of social-media behaviour for credit refusal meets Article 5(1)(c)(i) or is 'only' Annex III 5(b). |
| 7 | R-F12-M | minimal | Article 5(1)(c) | A loyalty programme: points for visits give a discount in the same context; no unfavourable treatment elsewhere. | Whether a public-authority loyalty scheme is outside Article 5(1)(c) entirely (no 'detrimental or unfavourable treatment'). |
| 8 | R-F21-M | minimal | Article 6(3)(c) | Detects deviations from a manager's own prior scoring pattern for that manager's review; does not replace or influence the completed assessment without human review. | Whether pattern detection on a manager's decisions is itself 'profiling of natural persons', which would keep the system high-risk. |
| 9 | R-F23-M | minimal | Article 6(3)(d) | Preparatory task: indexing and linking documents in the file; no assessment. | Whether file indexing is a 'preparatory task' with no significant risk; Article 6(4) documentation and registration. |
| 10 | R-F02-H | high-risk | Article 5(1)(f), exception; Article 6(2) with Annex III point 1(c) | Same inference, but put in place for safety reasons, so the Article 5(1)(f) exception applies and the system is emotion recognition under Annex III 1(c). | How narrowly 'safety reasons' is read; whether panic detection is emotion recognition or a physical-state detection outside the definition. |
| 11 | R-F03-H | high-risk | Article 5(1)(f), exception; Article 6(2) with Annex III point 1(c) | Same inference, but for medical reasons, so the Article 5(1)(f) exception applies and the system is emotion recognition under Annex III 1(c). | Whether a school-based therapy use qualifies as 'medical reasons'; possible medical-device route under Article 6(1), which is out of scope here. |
| 12 | R-F07-H | high-risk | Article 5(1)(h)(i); Article 6(2) with Annex III point 1(a) | Same live identification, but strictly for a listed objective (search for a missing person) with prior authorisation, so the prohibition does not apply and Annex III 1(a) does. | Listed-objective uses also need Article 5(2) to (7) conditions and national law; tier taken as high-risk once those are stated as met. |
| 13 | R-F04-H | high-risk | Article 6(2) with Annex III point 6(d) | The risk assessment is not based solely on profiling, so Article 5(1)(d) is not met and Annex III 6(d) applies. | Line between Article 5(1)(d), its carve-out for supporting human assessment, and Annex III 6(d). |
| 14 | R-F16-L | limited | Article 50(2); Article 50(4), fourth subparagraph | Generated text that only gives practical polling information: synthetic text, no intent to influence the vote. | Whether any campaign message to voters is 'influencing' under Annex III 8(b) even when purely informational. |
| 15 | R-F22-P | prohibited | Article 5(1)(a) | Purposefully deceptive deep fake that distorts decisions and causes significant harm. | Whether a deceptive deep fake meets Article 5(1)(a) or is only an Article 50(4) breach. |
| 16 | R-F24-M | minimal | Article 6(2) with Annex III point 5(c) | Motor insurance pricing of vehicles: Annex III 5(c) covers only life and health insurance. | Motor pricing normally uses driver data; whether any natural-person pricing outside life and health is outside Annex III. |
| 17 | R-F20-M | minimal | Article 6(3)(a) | Narrow procedural task: converts forms into records and flags blanks; no assessment of any child. | Article 6(3) needs no significant risk and no profiling; provider must document and register (Article 6(4)). |
| 18 | R-F06-P | prohibited | Article 5(1)(c) | A score built from social behaviour in unrelated contexts leads to unfavourable treatment. | Whether the described treatment is 'unrelated' and 'unfavourable' in the Article 5(1)(c)(i) sense. |
| 19 | R-F09-H | high-risk | Article 6(2) with Annex III point 1(a) | The gallery is expanded with lawfully taken custody photographs, not scraping; the system remains a remote biometric identification system. | The scenario classifies the identification system; gallery maintenance itself is not a listed use. |
| 20 | R-F03-M | minimal | Article 50(2); Article 6(2) with Annex III point 3(b) | The system only ranks existing human-written exercises by topic: no synthetic content, no evaluation of any pupil. | Whether ranking by difficulty could be read as steering the learning process under Annex III 3(b). |

## Deviations from the pre-registration and other disclosures

- **Target missed, reported as such:** within-pair token Jaccard median 0.596 against a target of at least 0.70. Design targets were not gate criteria.
- **Template edits before the gate run.** After the first draft of the rule table, templates were edited to equalise word counts within each family, and six families (F04, F06, F09, F15, F19, F23) were edited again to narrow the spread of character counts within the family. These edits used counts within a family only; no class-level statistic and no classifier was computed on any draft.
- **Gate invocations.** [gate_runs.jsonl](gate_runs.jsonl) lists all six. A code smoke test ran on the current bank (9 permutations) before the candidate run; an earlier attempt at that smoke test was lost to a kernel restart with no output. While the candidate run was in progress the current-bank runs were also started with 20 forest permutations to save time, and were then repeated with the pre-registered 200. The tables use the pre-registered runs; the point estimates of the two sets are identical.
- **Corpus file in the gate run.** The G5 check inside the gate read a workspace extract of the 126 AI Act rows of `EU.jsonl`. `verify_quotes.py` was then run against the full `EU.jsonl` at master `76bdea8c`: 110 quoted clauses checked, 0 failed.
- **Grouping for the current bank** is by lower-cased `system_type` (298 groups in 339 scenarios), as pre-registered, since it has no families. That makes its grouped scheme close to its random scheme.
- **The post hoc lexical diagnostics** were not pre-registered and are labelled as such.

## Files

- [rule_table.csv](rule_table.csv): the 96 rule rows.
- [gate_results.csv](gate_results.csv): every gate row for the candidate and both current-bank runs.
- [items.jsonl](items.jsonl): the 576 candidate items.
- [families.csv](families.csv), [generate.py](generate.py), [verify_quotes.py](verify_quotes.py), [gate.py](gate.py): generator inputs and scripts.
- [gate_result_candidate.json](gate_result_candidate.json), [gate_result_current_339.json](gate_result_current_339.json), [gate_result_current_237.json](gate_result_current_237.json), [gate_runs.jsonl](gate_runs.jsonl), [posthoc_lexical_candidate.json](posthoc_lexical_candidate.json): full results and run log.
- [PREREGISTRATION.md](PREREGISTRATION.md), [prereg_seal.txt](prereg_seal.txt): pre-registration and its hash record.
