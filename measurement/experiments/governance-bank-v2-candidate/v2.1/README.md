# Governance bank candidate v2.1 (research, not served, not an admitted bank)

Self-run research from 4 December 2026. Not independent, not signed, not a GSPC measurement, no legal determination.
Nothing here is served by the site, and no board row, `facts.json`, signed file or stamped file is touched.

## Why

Candidate v2 (parent folder) passed the original gate but a bag-of-words classifier scored 0.688 on families it had never
seen, and pair partners shared too little wording (median overlap 0.596 against a target of 0.70). v2.1 is a rebuild aimed
at both, under an amended gate fixed before the rebuild.

## Result in one line

v2.1 passes the amended gate G1 to G7 in its first complete run (lexical baselines on unseen families 0.321 at most,
bar 0.40; pair overlap median 0.809, minimum 0.654); v2 fails G6 and G7 under the same script. No lawyer has reviewed
any of the 96 rule rows, 31 are flagged, and two are ambiguously worded. See `GATE_REPORT.md`.

## What is here

| File | What it is |
|---|---|
| `PREREGISTRATION_AMENDMENT_1.md`, `amendment_1_seal.txt` | The amended gate (adds G6 and G7), hashed and committed before any v2.1 rule row existed. |
| `rule_table.csv` | 96 rule rows in 24 families: label, provision, quoted clause, decisive fact, template, paired row, review flag and note. |
| `families.csv` | Per family: the fields shared by all four labels. |
| `generate.py` | Deterministic generator (standard library, seed 20261204). `--check` reproduces `items.jsonl` byte for byte. |
| `items.jsonl` | The 576 candidate items (144 per class). |
| `verify_quotes.py` | Checks every quoted clause against `public/interop/corpus-v3/provisions/EU.jsonl`. |
| `gate.py` | The amended gate, G1 to G7 (numpy, scikit-learn, joblib). G1 to G5 are the v2 code, unchanged. |
| `gate_results.csv`, `gate_result_candidate_v2_1.json`, `gate_result_candidate_v2.json` | Gate rows and full results for v2.1 and for v2 under the amended gate. |
| `gate_result_smoke_current_bank.json` | Code check of the script on the current bank (2 permutations; its permutation p values are not results). |
| `gate_runs.jsonl`, `dev_runs.jsonl` | Every gate invocation; the two development runs of the one classifier allowed on drafts. |
| `dev_draft_1_rows.txt` | The abandoned first draft scored in development run 1. |
| `GATE_REPORT.md`, `governance_bank_v2_1_gate.png` | Result, before/after table, limits, rows for legal review; chart. |

## Reproduce

```
python3 generate.py --check
python3 verify_quotes.py
python3 gate.py --name candidate_v2_1 --items items.jsonl --rule-table rule_table.csv \
    --corpus ../../../../public/interop/corpus-v3/provisions/EU.jsonl
python3 gate.py --name candidate_v2 --items ../items.jsonl --rule-table ../rule_table.csv \
    --corpus ../../../../public/interop/corpus-v3/provisions/EU.jsonl
```

The full gate takes about 50 minutes per candidate on a loaded 10-core machine; nearly all of it is the random-forest permutation null in G1.

## Limits

- The labels follow the author's rule table. **No qualified lawyer has reviewed it.**
- The bank was built against word statistics, and one of the three gated classifiers was consulted twice during construction.
  Passing shows that simple classifiers cannot find the label on unseen families; it does not show that a language model cannot.
- The text is templated and reads less naturally than v2.
- Items in one family are not independent: 96 rule rows stand behind 576 items.
- The answer key is public here. A bank used for scoring needs fresh contexts from an unpublished seed.
- This is a candidate. It replaces nothing.

## Source text and licence

Quoted clauses are from Regulation (EU) 2024/1689 as published in the Official Journal, taken from the frozen corpus in
this repository (`text_licence`: EU reuse Decision 2011/833/EU, `text_published`: true). Source: EUR-Lex, (c) European
Union; only the Official Journal text is authentic. The item text is original to this repository.
