# Governance bank v2 candidate (research, not served, not an admitted bank)

Self-run research from 3 December 2026. Not independent, not signed, not a GSPC measurement, no legal determination.
Nothing here is served by the site, and no board row, `facts.json`, signed file or stamped file is touched.

## Why

The current governance bank (AI Act Evaluation Benchmark, NCSR Demokritos, CC-BY-4.0) can be solved from surface form:
a tree on four field word counts gets 189 of 237, every prohibited scenario lists four `input_data` items and 98 of 99
minimal ones list two, and no shortcut-balanced subset exists. This folder holds a candidate replacement that is
balanced by construction, plus the gate a replacement has to pass.

## What is here

| File | What it is |
|---|---|
| `PREREGISTRATION.md`, `prereg_seal.txt` | The admission gate and design targets, hashed and committed before any rule row or item existed. |
| `rule_table.csv` | 96 rule rows in 24 families. Each row: label, cited provision, the decisive clause quoted from the frozen corpus, the decisive fact, the template, the paired rule row, and a flag for legal review. |
| `families.csv` | Per family: the fields shared by all four labels (domain, system types, settings, data pool). |
| `generate.py` | Deterministic generator (standard library, seed 20261203). `--check` reproduces `items.jsonl` byte for byte. |
| `items.jsonl` | The 576 candidate items (144 per class), with rule row, provision, decisive fact and pair id on every item. `generate.py` also writes `items.csv`. |
| `verify_quotes.py` | Checks every quoted clause against `public/interop/corpus-v3/provisions/EU.jsonl` (CELEX 32024R1689). |
| `gate.py` | The pre-registered gate (numpy, scikit-learn, joblib). The same code runs on the candidate and on the current bank. |
| `gate_results.csv`, `gate_result_*.json`, `gate_runs.jsonl` | Every gate row, the full results, and a log of every invocation. |
| `GATE_REPORT.md` | Result, comparison with the current bank, limits, and the 20 rule rows that most need a lawyer. |
| `posthoc_lexical_candidate.json` | Post hoc word-classifier diagnostics (not pre-registered). |
| `governance_bank_v2_gate.png` | Chart: surface and word baselines, candidate against current bank. |
| `current_bank_reference.txt`, `graded_source_index.txt` | Where the current bank comes from, its sha256, and the 237 graded row indexes (the scenarios are not copied here). |

## Reproduce

```
python3 generate.py --check
python3 verify_quotes.py
python3 gate.py --name candidate --items items.jsonl --rule-table rule_table.csv \
    --corpus ../../../public/interop/corpus-v3/provisions/EU.jsonl
python3 gate.py --name current_339 --demokritos /path/to/scenarios.json
```

## Design in one paragraph

Each family has four rule rows, one per risk tier, and is built from two minimal pairs. The two sides of a pair share a
stem and differ in one legally decisive fact (for example live identification for the police in a public place against
identification from stored recordings; emotion inference at work for appraisal against the same inference for safety
reasons; points for social behaviour that cost a childcare place against loyalty points that earn a discount in the
same place). In every generated context the four items share byte-identical `role`, `system_type`, `domain` and
`input_data`, and their `intended_use` has the same word count, so field lengths, item counts and format cues carry no
label information by construction.

## Candidate v2.1 (4 December 2026)

A rebuild under an amended gate is in [`v2.1/`](v2.1/README.md). It passes G1 to G7 in its first complete run; this v2 candidate
fails the two added criteria (lexical baselines on unseen families, and pair overlap). Neither has had legal review.

## Result in one line

The candidate passes the five pre-registered gate criteria and the current bank fails all five under the same code; a bag-of-words
classifier still reaches 0.688 balanced accuracy on unseen families, and no lawyer has reviewed the labels. See `GATE_REPORT.md`.

## Limits

- The labels follow the author's rule table. **No qualified lawyer has reviewed it.** A rule table can encode a misreading.
- The text is templated. It may be easier or harder than real cases, and the appended operational modifiers read stiffly.
- Items in one family are not independent. For comparing models on legal reasoning the effective sample is nearer the
  96 rule rows (48 pairs) than the 576 items.
- Scope is Article 5(1)(a) to (h) as enacted, Article 6(2) with Annex III, Article 6(3), and Article 50(1) to (4).
  Out of scope: Article 5(1)(ba) and (bb) and Article 6(1a) to (1c) as inserted by Regulation (EU) 2026/1744, the
  Article 6(1) / Annex I product route, Article 2 exclusions, Chapter V, recitals and Commission guidelines.
- The item file with labels is public here, and the generator is deterministic. A bank used for scoring would need
  fresh contexts from a seed that is not published.
- This is a candidate. Passing the gate shows the surface shortcuts are gone; it does not show the labels are right.

## Source text and licence

Quoted clauses are from Regulation (EU) 2024/1689 as published in the Official Journal, taken from the frozen corpus in
this repository (`text_licence`: EU reuse Decision 2011/833/EU, `text_published`: true). Source: EUR-Lex, (c) European
Union; only the Official Journal text is authentic. The item text is original to this repository.
