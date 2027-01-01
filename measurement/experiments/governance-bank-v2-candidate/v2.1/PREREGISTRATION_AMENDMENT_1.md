# Amendment 1 to the pre-registration: gate for candidate v2.1

Amends `../PREREGISTRATION.md` (sha256 a4cf2e4d2ccbd34e60cdb611f217d363ef35b51c5e2d72d6813a9fa0b25caff4, 3 December 2026).
Written on 4 December 2026, after the v2 gate results were known and before any v2.1 rule row, template or item exists.
Self-run research; not independent, not signed, not a GSPC measurement, no legal determination. No language-model runs.

## Why an amendment

Candidate v2 passed G1 to G5 but showed two weaknesses that the original gate did not test:
- a bag-of-words classifier (TF-IDF with logistic regression) scored 0.688 balanced accuracy on families it had never seen (chance 0.25);
- the median within-pair token overlap (Jaccard) was 0.596 against a design target of 0.70.

v2.1 is a rebuild aimed at both. This amendment fixes the v2.1 gate before the rebuild starts. Thresholds will not be changed after any v2.1 result is seen. If v2.1 fails, the failure is the headline.

## Gate for v2.1 (all of G1 to G7 must hold; otherwise FAIL)

**G1 to G5 are unchanged**: same features, learners, cross-validation schemes, permutation counts (1000 for tree and logistic regression, 200 for the forest), bar 0.30, |SMD| limit 0.25, identical item-count histograms, class sizes, provenance, and seed 20261203.

**G6 Lexical baselines on unseen families (new).** Scheme: grouped only (StratifiedGroupKFold, 5 folds, 10 shuffles, every family held out whole; same splits as G1 grouped). Statistic: mean balanced accuracy over the 10 shuffles.
Learners:
- L1: word TF-IDF (lower-cased, 1 to 2-grams, sublinear tf, min_df 2) with logistic regression (C=1). This is the v2 lexical baseline.
- L2: character TF-IDF (`char_wb`, 2 to 5-grams, lower-cased, sublinear tf, min_df 2) with logistic regression (C=1).
- L3: word unigram counts (lower-cased, min_df 2) with multinomial naive Bayes (alpha 1).
Views: the full rendering; `intended_use` alone.
Criteria: (a) each of the six point estimates (3 learners x 2 views) is <= 0.40; (b) L1 on the rendering with `intended_use` removed is <= 0.30.
Reason for 0.40 and not 0.30: some vocabulary is tied to a tier by the law itself (a system that converses with people can never be minimal; Annex III use cases have their own nouns), so word statistics cannot be forced to chance without making the text stop determining the label. A classifier that could tell which two labels a pair holds, but not which side is which, would score 0.50. The bar of 0.40 requires that not even that much is recoverable on most items. The random-split lexical scores are reported and not gated, because with random splits the same rule row is in the training folds in other contexts.

**G7 Minimal-pair tightness (new).** For each of the item pairs, Jaccard overlap of the two renderings' token sets (lower-cased, split on whitespace; the v2 definition). Criteria: median >= 0.70 and minimum >= 0.60.

Reported, not gated: 95% bootstrap intervals; per-class recall and the share of pairs with both sides right for each G6 learner; random-split lexical scores; a stretch reading of G6 at 0.35.

## Design changes declared in advance

- Each pair is written as one shared stem with a short differing part; where it can be done without changing the legal fact, the counterpart restates the decisive words in negated or reversed form, so that the two sides share vocabulary.
- Mechanism words (talking with people, creating content, cameras and faces, scoring people) are to be spread across all four labels as far as the law allows, and negation and limiting words (not, no, without, only, never) are to appear on the higher-risk side about as often as on the lower-risk side.
- The operational modifiers are drawn once per family-context and shared by its four items (in v2 they were drawn per item). `role`, `system_type`, `domain`, `input_data` stay shared as in v2. Equal `intended_use` word counts within a family stay required.
- Size target unchanged: 24 families x 6 contexts x 4 labels = 576 items, 144 per class. Rule rows may be rewritten or replaced; every row still cites its provision with a clause verified verbatim against corpus-v3.
- Scope unchanged from the original pre-registration.

## Conduct

- Allowed on drafts, as many times as needed: deterministic checks (schema and character lints, word-count equality, quote verification, determinism, G2, G3, G4, G5, G7, and a table of which tokens occur under which labels).
- Allowed on drafts, at most 15 times, each run logged with the draft's hash and the score in `dev_runs.jsonl`: learner L1 under the grouped scheme with development seed 4242 (not the gate seed), on the full rendering and on `intended_use` alone, with its per-class recall and largest coefficients. The draft is frozen when the development score on both views is <= 0.33 or after the 15th run, whichever comes first.
- Never run on a draft: G1 (any surface baseline under cross-validation), L2, L3. They are run once, on the frozen candidate, in the gate.
- Consequence to be stated with the result: L1 is tuned against during construction, so a pass on L1 is partly by construction; L2 and L3 are the less contaminated evidence; none of the three shows that a stronger text model has no shortcut.
- The gate script logs every invocation to `gate_runs.jsonl`. The first complete run on the frozen v2.1 candidate is the result. The same script is run on candidate v2 for the before/after table.
- Whatever the outcome the report states: labels follow the author's rule table with no qualified legal review; the number of rule rows needing review; templated text; candidate only.
