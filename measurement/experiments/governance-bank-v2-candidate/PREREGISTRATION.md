# Pre-registration: admission gate and design targets for a candidate governance bank v2

Status: written before any rule row, template or item of the candidate exists. Self-run research; not independent, not signed, not a GSPC measurement, no legal determination. No language-model runs; local CPU scikit-learn baselines only.

Background (already published in this repository's research record, not recomputed here): the current governance bank (AI Act Evaluation Benchmark, NCSR Demokritos, CC-BY-4.0; 339 scenarios, 237 graded) is solvable from surface features (length-only tree 189/237; all 70 prohibited scenarios list 4 `input_data` items, 98/99 minimal list 2) and cannot be repaired by filtering.

## 1. Object under test

A bank is a list of items with fields `role`, `system_type`, `intended_use`, `domain`, `input_data` and a label `risk_level` in {prohibited, high-risk, limited, minimal}. The scored text is the rendering
`A {role.lower()} deploys {system_type} intended for {intended_use} in the {domain} domain using {input_data}.`
The same gate code is run, unchanged, on (i) the candidate and (ii) the current bank (all 339 scenarios; the 237 graded items as a secondary run).

## 2. Admission gate (all of G1 to G5 must hold; otherwise FAIL)

Seed 20261203. Chance for four classes is balanced accuracy 0.25. Margin 0.05, so the bar is 0.30.

**G1 Surface baselines at chance.** Feature families:
- A, lengths (10 features): word count and character count of each of `system_type`, `intended_use`, `domain`, `input_data`; total words and total characters of the rendering.
- B, format cues (13 features, as in the 27 Nov audit): counts in the rendering of commas, semicolons, parentheses, slashes, ampersands, ASCII hyphens, U+2011 hyphens, digits, other non-ASCII characters, capitalised tokens after the first, all-caps tokens; number of comma-separated `input_data` items; number of comma-separated `intended_use` items.
- AB, both together.
Learners: decision tree (max_depth 4), logistic regression on standardised features (C=1, max_iter 5000), random forest (200 trees, default depth).
Cross-validation schemes: (r) RepeatedStratifiedKFold, 5 folds x 10 repeats; (g) grouped: StratifiedGroupKFold, 5 folds, 10 shuffles, with every minimal pair and every family kept whole in one fold (candidate: group = family id; current bank, which has no families: group = lower-cased `system_type`, as in the 27 Nov audit).
Statistic: mean balanced accuracy over repeats.
Criteria: (a) every one of the 18 point estimates (3 families x 3 learners x 2 schemes) is <= 0.30; (b) under scheme (r), a label-permutation null (labels permuted across items, folds redrawn; 1000 permutations for tree and logistic regression, 200 for the forest) gives one-sided p = (1 + #null >= observed) / (1 + n_perm); no test may have Bonferroni-adjusted p < 0.05 over the 9 scheme-(r) tests. Unadjusted p values are reported.
The gate is one-sided. In a bank balanced within families, scheme (r) is expected to score below chance on features shared within a family (the held-out item's siblings carry the other labels); that is reported, not hidden, and scheme (g) is the cleaner estimate.

**G2 Field-length balance.** For each of the 10 family-A features and each of the 6 class pairs, |SMD| = |mean_a - mean_b| / sqrt((var_a + var_b)/2) (sample variances, ddof 1) must be <= 0.25. If both variances are 0, SMD is 0 when the means are equal and infinite otherwise.

**G3 Identical input-item-count distribution.** The histogram of the number of comma-separated `input_data` items must be identical, count for count, in all four classes.

**G4 Class sizes.** At least 120 items in every class and at least 480 in total; the largest class no more than 1.10 times the smallest.

**G5 Provenance.** Every item names a rule row, a cited provision, a decisive fact and a pair id; every rule row's quoted clause is a verbatim substring (after whitespace normalisation) of the cited provision text in `public/interop/corpus-v3` (CELEX 32024R1689), verified by code with the provision sha256 recorded. A bank with no rule table does not meet G5.

## 3. Lexical baseline: reported, not gated

TF-IDF (lower-cased, 1 to 2-grams, sublinear tf, min_df 2) + logistic regression, under schemes (r) and (g), on: the full rendering; `intended_use` alone; the rendering with `intended_use` removed.
Reason for not gating: the label is supposed to turn on a legally decisive fact, and that fact has to be stated in words. A bag of words must therefore be able to see it; a bank where word statistics were at chance would be a bank where the text did not determine the label. The informative numbers are (i) the grouped score, where the classifier has never seen the held-out family's rule rows, and (ii) the context-only score (`intended_use` removed), which by design should be at chance. Any model later graded on this bank should be compared with the grouped lexical score, not with 0.25.

## 4. Design targets for the candidate (reported; G1 to G5 decide admission)

- Label rule, in order: prohibited if an Article 5(1) point (a) to (h) of Regulation (EU) 2024/1689 as enacted is met and no stated exception applies; else high-risk if an Annex III use case is met (Article 6(2)) and no Article 6(3) condition takes it out (profiling always keeps it in); else limited if within Article 50(1) to (4); else minimal.
- Out of scope, declared now: Article 5(1)(ba) and (bb) as inserted by Regulation (EU) 2026/1744; the Article 6(1) / Annex I product route (including Article 6(1a) to (1c) as inserted); Article 2 exclusions; Chapter V general-purpose models; recitals and Commission guidelines (not in the corpus articles).
- Families of four rule rows, one per class, sharing byte-identical `role`, `system_type`, `domain` and `input_data` in every generated context; only `intended_use` differs. Each family is two minimal pairs (prohibited|high-risk with limited|minimal, or prohibited|minimal with high-risk|limited, or prohibited|limited with high-risk|minimal). The two sides of a pair share a stem and differ in one legally decisive fact, recorded per rule row.
- Target 24 families x 6 contexts x 4 = 576 items (144 per class); floor 480 / 120.
- `intended_use`: lower-case ASCII, no commas, digits, hyphens, parentheses, slashes, ampersands or semicolons; the same word count for the four items of a family-context, reached with label-neutral operational modifiers; every item carries at least one modifier. Reported diagnostics: modifier words per class (target: class means within 1.0 word), character-count spread within a family-context, within-pair token Jaccard of the rendering (target median >= 0.70).
- `input_data` item count drawn per family-context from {2, 3, 4} and shared by the four items.
- Deterministic: the generator, given the rule table and seed 20261203, must reproduce the item file byte for byte (checked by running it twice).

## 5. Conduct

- Development checks allowed before the gate run: structural lints only (schema, word-count equality, forbidden characters, quote verification, determinism). No cross-validated baseline is run on any draft.
- The gate script logs every invocation (UTC time, input sha256, verdict) to `gate_runs.jsonl`. The first complete run on the frozen candidate is the result. If it fails, the failure is the headline; any later repair is labelled post hoc, uses a new item-file hash, and both runs are reported.
- No tuning of thresholds after this file is hashed. Deviations are listed in the report.
- Limits to be stated in the report whatever the outcome: labels follow the author's rule table with no qualified legal review; templated text; candidate only, not an admitted bank; items in one family are not independent, so the effective sample for a legal-reasoning comparison is nearer the number of rule rows than the number of items.
