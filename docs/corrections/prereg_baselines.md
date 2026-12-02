# Pre-registration: trivial-baseline sweep over GSPC model-comparison axes

Registered: 2026-11-25, before any bank item or gold label was downloaded for this sweep.
Evidence-ladder target: L2 (pre-registered) analysis run on L3 data (the published, held banks).
Scope: every axis on the live board (GET https://councilof.ai/api/gspc) whose kind is model-comparison.
Data access: read only. Banks come from each axis's dataset link on Hugging Face. Nothing is published, and no PR is opened.

## 1. Unit and items
- Unit = one bank item that the board scores.
- Items = the same items the board uses: the bank rows behind the board's n for that axis. Canary or held-back rows the board excludes are excluded here too.
- If the bank's row count differs from the board's n and the board's subset cannot be identified, the baselines run on the whole bank. The row is then marked provisional and the mismatch is stated in the note.
- Gold label = the field the axis scorer compares a model answer against.

## 2. Assessability
An axis is ASSESSABLE only when both of these hold:
(a) its items and per-item gold labels can be downloaded;
(b) the gold label is categorical. That means a finite label set such as binary, multi-class, or a multiple-choice option key.

An axis is NOT_ASSESSABLE when any of these holds:
- only aggregate counts are published;
- the items or gold cannot be downloaded;
- the gold is free text with no finite label set;
- the board publishes neither a fleet mean nor per-model results, so the flag rule cannot be evaluated.

Nothing is inferred, imputed or simulated for a NOT_ASSESSABLE axis.

## 3. Baselines (all of them, on every assessable axis)
Text features use the item's prompt text. For multiple-choice items they use the option texts.
Tokenisation: lowercase, then the regex [a-z0-9']+.

B1 Majority class.
- Predict the most frequent gold label among all items.
- For multiple choice, predict the most frequent correct option position.

B2 Label-prior random.
- Draw each prediction from the empirical gold-label distribution, using numpy default_rng(20261125).
- One draw is reported. The analytic expectation sum(p_k^2) goes in the note.

B3 Length / word-count threshold, fitted by leave-one-out (LOO).
- Feature: prompt word count. For multiple choice: each option's word count.
- For each held-out item, fit on the other n-1 items:
  - categorical: a one-threshold decision stump on word count, with each side predicting its majority label;
  - multiple choice: the rule "pick longest" or "pick shortest", whichever scores higher on the n-1 items.
- Then predict the held-out item.

B4 Keyword / lexical classifier, fitted by LOO.
- Multinomial naive Bayes on unigram counts with Laplace alpha = 1, trained on n-1 items to predict the held-out item.
- For multiple choice: train NB with "correct" versus "incorrect" as the classes over the option texts of the n-1 items. Then pick the held-out item's option with the highest log-odds of being correct.

B5 Shuffled-label control.
- Permute the gold labels across items with default_rng(20261125).
- Run B4 (LOO) on the permuted labels and score against the permuted labels.
- Its value is reported. The mean over 100 permutations (seeds 20261125+i) goes in the note.
- B5 is a pipeline-leak control. It is NOT eligible as "best trivial baseline".

## 4. Metric
- Accuracy = correct / n on the items in section 1.
- Each accuracy gets a Wilson 95% score interval (z = 1.959964).

## 5. Board comparators (read from the live board on the run date)
- Fleet mean:
  - the axis row's published fleet-mean field, if present;
  - otherwise, the unweighted mean of k/n over every model the axis row publishes.
- Leader interval:
  - the leader's published interval, if present;
  - otherwise, the Wilson 95% interval of the leader's published k/n. The leader is the model with the highest published k/n.

## 6. Flag rule (fixed before seeing any data)
- best = max(B1, B2, B3, B4) accuracy.
- FLAGGED if best >= fleet mean, OR leader_lo <= best <= leader_hi.
- NOT_FLAGGED otherwise.
- If only one comparator exists, the rule is evaluated on that one, and the note says so.
- Taking the max over four baselines biases "best" upward. This is accepted here as a conservative screen, and stated as a limit.

## 7. Outputs
- baselines_sweep_20261125.csv. Columns: axis, n, gold source, each baseline's accuracy and CI, board fleet mean, leader interval, verdict, note.
- baselines_report.md: one page, one chart, limits stated.

## 8. Amendments
Any change after this file is hashed is logged in the report as a deviation, with its reason.
