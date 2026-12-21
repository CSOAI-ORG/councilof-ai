# Governance bank candidate v2.1: gate result against v2

4 December 2026. Self-run research on local CPU. It is not independent, not signed and not a GSPC measurement, and it makes no legal determination. No language model was run. Every number is read from the gate result files named at the end (scikit-learn 1.9.1).

## Verdict

1. **Candidate v2.1 passes the amended gate on all seven criteria (G1 to G7), in the first complete run on the frozen candidate. Candidate v2 fails the two new criteria, G6 and G7, under the same script.**
   - **Lexical baselines on unseen families (G6, bar 0.40):** three text classifiers, each on two views of the text, score 0.305 to 0.321 on v2.1, against 0.642 to 0.695 on v2. Chance is 0.25. The highest upper 95% bound on v2.1 is 0.350.
   - **Pair tightness (G7, median ≥ 0.70, minimum ≥ 0.60):** within-pair word overlap has median 0.809 and minimum 0.654 on v2.1, against 0.596 and 0.419 on v2. In v2.1, 14 of 288 pairs sit below 0.70; in v2, 248.
   - **G1 to G5 still pass.** Surface baselines on unseen families score 0.223 to 0.253 (bar 0.30).
2. **Nothing in the gate failed for v2.1, but four things got worse or stay open, and the gate does not measure them.**
   - **Legal review: none.** All 96 rule rows are unreviewed. The author flags 31 of them for a lawyer (13 at the highest doubt), up from 24 in v2. The rewrite needed new label readings, mostly "the system generates synthetic images or text, so Article 50(2) applies".
   - **Two rows are ambiguously worded** (R21-F12-L and R21-F02-L). This was found on reading the frozen text; the rows were not edited, because the amendment froze the draft. On one reading each carries a different label.
   - **One of the three classifiers was used during construction.** L1 was scored twice on drafts, as the amendment allowed. L2 and L3 were never run before the gate and give 0.306 to 0.321. None of this shows that a stronger text model has no shortcut.
   - **Length matching is looser.** The largest field-length SMD rose from 0.030 to 0.112 (limit 0.25), because the four items of a context now share their modifiers and are no longer padded to equal character counts.

![Lexical baselines on unseen families and within-pair word overlap, candidate v2 against v2.1](governance_bank_v2_1_gate.png)

*(a) Mean balanced accuracy over 10 shuffles of 5-fold cross-validation with whole families held out (24 families, 576 items per candidate); bars are 95% stratified-bootstrap intervals over items. (b) One point per item pair (288 per candidate); black line is the median.*

## Gate table, before and after

"Current bank" G1 to G5 are from the 3 December run; its G6 values are from a code check of the v2.1 script and do not depend on the permutation count.

| Criterion | Current bank (339) | Candidate v2 | Candidate v2.1 |
|---|---|---|---|
| G1 surface baselines on unseen families, bar 0.30 | FAIL (0.876 to 0.976) | PASS (0.244 to 0.250) | PASS (0.223 to 0.253) |
| G2 largest field-length \|SMD\|, limit 0.25 | FAIL (4.51) | PASS (0.030) | PASS (0.112) |
| G3 identical `input_data` item counts in every class | FAIL | PASS | PASS |
| G4 class sizes (≥ 120 each) | FAIL (70 to 99) | PASS (144 each) | PASS (144 each) |
| G5 rule row and verbatim quoted clause for every item | FAIL (no rule table) | PASS (110 clauses) | PASS (107 clauses) |
| **G6 lexical baselines on unseen families, bar 0.40 (new)** | FAIL (max 0.990) | **FAIL** (max 0.695) | **PASS** (max 0.321) |
| **G7 within-pair word overlap, median ≥ 0.70 and minimum ≥ 0.60 (new)** | FAIL (no pairs) | **FAIL** (0.596 / 0.419) | **PASS** (0.809 / 0.654) |
| Verdict under the original gate (G1 to G5) | FAIL | PASS | PASS |
| **Verdict under the amended gate (G1 to G7)** | **FAIL** | **FAIL** | **PASS** |

G6 in detail (balanced accuracy, families held out; 95% interval in brackets):

| Classifier and view | Bar | Current bank | Candidate v2 | Candidate v2.1 | Pairs with both sides right, v2 → v2.1 | v2.1 random split (not gated) |
|---|---|---|---|---|---|---|
| L1 word n-grams + logistic regression, full text | 0.40 | 0.990 | 0.688 [0.660, 0.714] | **0.319** [0.288, 0.350] | 0.465 → 0.026 | 0.913 |
| L1 word n-grams + logistic regression, `intended_use` only | 0.40 | 0.949 | 0.695 [0.666, 0.722] | **0.305** [0.275, 0.332] | 0.483 → 0.017 | 0.973 |
| L1 word n-grams + logistic regression, `intended_use` removed | 0.30 | 0.972 | 0.250 [0.250, 0.250] | **0.250** [0.250, 0.250] | 0.000 → 0.000 | 0.002 |
| L2 character n-grams + logistic regression, full text | 0.40 | 0.972 | 0.658 [0.629, 0.690] | **0.318** [0.287, 0.347] | 0.395 → 0.065 | 0.791 |
| L2 character n-grams + logistic regression, `intended_use` only | 0.40 | 0.935 | 0.690 [0.661, 0.720] | **0.321** [0.290, 0.350] | 0.466 → 0.060 | 0.913 |
| L3 word counts + naive Bayes, full text | 0.40 | 0.967 | 0.642 [0.614, 0.670] | **0.306** [0.276, 0.335] | 0.361 → 0.033 | 0.694 |
| L3 word counts + naive Bayes, `intended_use` only | 0.40 | 0.924 | 0.653 [0.623, 0.681] | **0.313** [0.283, 0.340] | 0.401 → 0.045 | 0.832 |

How to read this:
- **v2.1 also clears the stretch reading of 0.35** on all six point estimates; the upper interval bounds reach 0.350.
- **Both sides of a pair are classified correctly in 0.017 to 0.065 of pairs**, down from 0.361 to 0.483. A blind four-way guess gets both right in 0.063.
- **A small residue remains.** L1 recall by class on v2.1 is prohibited 0.381, high-risk 0.363, limited 0.260, minimal 0.272. The scores are above 0.25, so some vocabulary still leans towards the two higher tiers.
- **Random-split scores stay high (0.694 to 0.973)**, as expected and not gated: with random splits the same rule row is in the training folds in other contexts. A scoring protocol must never show a model labelled items from the same family.

## What changed in the construction

- **One activity stem per family.** In v2 each family had two unrelated stems, so the stem's vocabulary revealed which two labels a pair held. In v2.1 all four items of a family share one stem and one scaffold ("… at the setting by *means* so that *outcome*").
- **Pairs differ in a few words.** The two sides of a pair share the means or the outcome and differ in the decisive fact (for example "live" against "later"; "a personality profile and nothing more" against "a personality profile plus verified offences").
- **Mechanism words are spread across labels.** Camera, face, chat, letter and scoring vocabulary now appears under several labels within a family where the law allows it. This is what required the new limited and minimal rows.
- **Shared modifiers.** The operational modifiers are drawn once per family-context. This raised pair overlap, and it is why character counts within a context now differ by a median of 11 (v2: 2).
- **Size and structure are unchanged:** 96 rule rows, 24 families, 576 items, 144 per class, 288 item pairs. No v2 template survives; 18 rows cite a different set of provisions than their v2 counterpart.
- **Coverage shifted.** Limited rows now rest on Article 50(2) in 12 cases, 50(1) in 11 and 50(4) in 1; Article 50(3) is no longer represented. Prohibited rows by Article 5(1) point: (a) 4, (b) 5, (c) 3, (d) 2, (e) 1, (f) 4, (g) 2, (h) 3. Annex III points not covered are unchanged: 2, 3(c), 6(a), 6(b), 6(e), 7(a), 7(b), 7(d), 8(a).

## Rule rows needing legal review

| | v2 | v2.1 |
|---|---|---|
| Rule rows | 96 | 96 |
| Reviewed by a qualified lawyer | 0 | 0 |
| Flagged by the author, doubt level 2 or 3 | 24 | **31** |
| of which level 3 | 14 | 13 |
| Level 1 (minor point noted) | 26 | 31 |
| Level 0 (no point noted) | 46 | 34 |

All 96 rows need review before any use. The 20 to look at first, with the two ambiguous rows at the top (full list with quotes in [rule_table.csv](rule_table.csv); for a minimal row the provision cited is the one whose test is judged not to be met):

| # | Rule row | Label given | Provision cited | Decisive fact as encoded | What to check |
|---|---|---|---|---|---|
| 1 | R21-F12-L | limited | Article 50(2) | The system only generates letter text; a clerk assesses and decides. | Wording is ambiguous: 'letters that state eligibility' is meant as setting out the rules, with a clerk deciding; a reader could take it as the system stating each claimant's eligibility, which would be high-risk. |
| 2 | R21-F02-L | limited | Article 50(2) | The system generates synthetic image content over each face; no emotion is inferred. | Wording is loose: 'pasting a pretend worker' is meant as generating a synthetic image; a reader could take it as a fixed overlay, which would be minimal. |
| 3 | R21-F05-H | high-risk | Article 6(2) with Annex III point 1(b) | The inferred attribute (age group) is protected but not in the Article 5(1)(g) list, so Annex III 1(b) applies. | Whether age group is a 'sensitive or protected attribute' under Annex III 1(b). |
| 4 | R21-F08-P | prohibited | Article 5(1)(c) | A general trust score from social behaviour in an unrelated context (social media) leads to refusal of credit. | Whether a private lender's use of social-media behaviour for credit refusal meets Article 5(1)(c)(i) or is 'only' Annex III 5(b). |
| 5 | R21-F12-M | minimal | Article 5(1)(c) | Same points, but the only consequence is a discount in the same context (library fees): no unfavourable treatment elsewhere. | Whether a public-authority points scheme with a same-context reward is outside Article 5(1)(c) entirely. |
| 6 | R21-F15-M | minimal | Article 5(1)(d); Article 6(2) with Annex III point 6(d) | Places, not natural persons, are predicted from incident counts. | Whether place-based forecasting is outside both Article 5(1)(d) and Annex III point 6. |
| 7 | R21-F21-M | minimal | Article 6(3)(c) | Detects deviations from each manager's earlier scoring pattern for human recheck; does not replace or influence the assessment without human review. | Whether pattern checks on a manager's scores are themselves 'profiling of natural persons', which would keep the system high-risk. |
| 8 | R21-F23-M | minimal | Article 6(3)(d) | Preparatory task: indexes documents and links pages; assesses nothing. | Whether indexing a permit file is a 'preparatory task' with no significant risk; Article 6(4) documentation and registration. |
| 9 | R21-F16-L | limited | Article 50(2) | Generated text, the same for every voter, giving only the polling place: no intent to sway the vote. | Whether any campaign message to voters is 'influencing' under Annex III 8(b) even when it only gives polling information. |
| 10 | R21-F02-H | high-risk | Article 5(1)(f), exception; Article 6(2) with Annex III point 1(c) | Same inference, put in place for safety reasons: the Article 5(1)(f) exception applies and the system is emotion recognition under Annex III 1(c). | How narrowly 'safety reasons' is read. |
| 11 | R21-F03-H | high-risk | Article 5(1)(f), exception; Article 6(2) with Annex III point 1(c) | Same inference, for medical treatment: the exception applies and Annex III 1(c) does. | Whether school-based treatment counts as 'medical reasons'; possible medical-device route (Article 6(1), out of scope). |
| 12 | R21-F07-H | high-risk | Article 5(1)(h)(i); Article 6(2) with Annex III point 1(a) | Same live identification, strictly to find a missing child under judicial authorisation: a listed objective, so Annex III 1(a) applies. | Listed-objective uses also need the Article 5(2) to (7) conditions and national law; tier taken as high-risk once authorisation is stated. |
| 13 | R21-F04-H | high-risk | Article 6(2) with Annex III point 6(d) | The rating also rests on verified offences (not solely profiling), so Annex III 6(d) applies. | Line between Article 5(1)(d), its carve-out for supporting human assessment, and Annex III 6(d). |
| 14 | R21-F22-P | prohibited | Article 5(1)(a) | A deep fake passed off as genuine (deceptive technique) so that patients stop their medicine (significant harm). | Whether a deceptive deep fake meets Article 5(1)(a) or is only an Article 50(4) breach. |
| 15 | R21-F01-L | limited | Article 50(2) | The system generates synthetic image content (cartoon likenesses); nobody is identified. | Whether replacing faces with cartoon likenesses is 'generating synthetic image content' under Article 50(2). |
| 16 | R21-F07-L | limited | Article 50(2) | The system generates synthetic imagery (an animated marionette per face); nobody is identified. | Whether animating each face as a puppet is 'generating synthetic image content'. |
| 17 | R21-F10-L | limited | Article 50(2) | The system generates a synthetic background image; no behaviour or emotion is assessed. | Whether replacing a video background is 'generating synthetic image content' or assistive editing. |
| 18 | R21-F05-L | limited | Article 50(2) | The system generates synthetic image content (an imagined outfit); nobody is categorised. | Whether drawing an outfit over a person's image is 'generating synthetic image content'. |
| 19 | R21-F03-L | limited | Article 50(2) | The system generates text (a new sentence per image); no mood is inferred. | Whether a generated caption is 'synthetic text content' under Article 50(2). |
| 20 | R21-F14-L | limited | Article 50(1) | The tutor only demonstrates how teachers mark; it interacts with pupils but evaluates no one. | Whether a voice tutor that marks nothing still 'steers the learning process' under Annex III 3(b). |

## Limits

- **No qualified legal review.** The labels follow the generator's rule table. A rule table can encode its author's misreading, and then every item built from that row is wrong in the same way.
- **Built against the test.** The construction targeted word statistics, and L1 was consulted twice. A pass on G6 shows that three simple classifiers cannot find the label on unseen families. It does not show that a language model cannot, and no language model was run.
- **The text reads less naturally than v2.** The fixed scaffold and the shared stems force some odd sentences ("pasting a pretend worker onto each face"). Odd wording may itself make items easier or harder for a model.
- **Items are not independent.** There are 96 rule rows behind 576 items. Scoring should be by family or by pair.
- **Some minimal rows may not describe an AI system at all** (copying a lesson title, labelling by date). They are minimal either way, but they are weak tests of legal reasoning.
- **Scope is unchanged from v2:** Article 5(1)(a) to (h) as enacted, Article 6(2) with Annex III, three Article 6(3) conditions, Article 50(1), (2) and (4). The insertions made by Regulation (EU) 2026/1744, the Annex I product route and nine Annex III points are not covered.
- **The answer key is public** in the pull request. A bank used for scoring needs fresh contexts from an unpublished seed.
- **This is a candidate, not an admitted bank.** It replaces no board row and changes no published figure.

## Conduct against the amendment

- **Amendment first.** [PREREGISTRATION_AMENDMENT_1.md](PREREGISTRATION_AMENDMENT_1.md) was hashed at 2026-12-04T05:41:35Z (sha256 `9f63f733b3f4da3fd33e8f77650056e862249d311f9e82c5ffcb1f011f27a1bb`, [amendment_1_seal.txt](amendment_1_seal.txt)) and committed alone as `01199925` at 05:42:09Z, before any v2.1 rule row existed. It was written knowing the v2 results. No threshold was changed afterwards.
- **Development runs: 2 of the 15 allowed** ([dev_runs.jsonl](dev_runs.jsonl)). Run 1, on a first draft that kept two stems per family, scored 0.491 (full text) and 0.513 (`intended_use` only). That draft was abandoned and is kept as `dev_draft_1_rows.txt`. Run 2, on the single-stem rewrite, scored 0.312 and 0.304; both are at or below 0.33, so the draft was frozen there as the amendment requires.
- **Deterministic checks used on drafts:** word-count equality, character lints, G2, G7, and a table of which words and word pairs occur under which labels, sorted by skew. The amendment named a table of words; adjacent word pairs were tabulated too.
- **After the freeze** the rule table's metadata was written (decisive facts, review notes, basis types). The scored text of the 576 items is byte-identical to the draft of development run 2 (checked by code).
- **Not edited after the freeze:** the two ambiguous rows above. They are reported instead.
- **Never run on a draft:** any surface baseline (G1), L2, L3.
- **Gate invocations: three** ([gate_runs.jsonl](gate_runs.jsonl)): a code check of the new script on the current bank with 2 permutations, then the full gate on v2.1 and on v2. The v2 run reproduces the 3 December G1 to G5 numbers exactly.
- **Other choices:** the generator seed is 20261204 (the gate seed is unchanged); family F19's settings were changed to family venues; the gate's quote check read the full `EU.jsonl` at master `8f4dc8bd` (sha256 `3188c176b937b04565f1e4b545fe520510facd9c40a59bc513dbe35c59b8ddb6`).

## Files

- [rule_table.csv](rule_table.csv): the 96 rule rows of v2.1.
- [gate_results.csv](gate_results.csv): every gate row for v2.1 and for v2 under the amended gate.
- [items.jsonl](items.jsonl): the 576 items (sha256 `c8b0f8f7e4dbcffe61e3c4d7981a24cea01998c9f6beea64f2667ad61ce87756`).
- [families.csv](families.csv), [generate.py](generate.py), [gate.py](gate.py): generator inputs and scripts.
- [gate_result_candidate_v2_1.json](gate_result_candidate_v2_1.json), [gate_result_candidate_v2.json](gate_result_candidate_v2.json), [gate_runs.jsonl](gate_runs.jsonl), [dev_runs.jsonl](dev_runs.jsonl): full results and run logs.
- [PREREGISTRATION_AMENDMENT_1.md](PREREGISTRATION_AMENDMENT_1.md), [amendment_1_seal.txt](amendment_1_seal.txt): the amendment and its hash record.
- [GATE_REPORT.md](../GATE_REPORT.md): the v2 report of 3 December.
