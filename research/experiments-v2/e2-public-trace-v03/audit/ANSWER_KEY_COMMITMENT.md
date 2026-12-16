# E2 blinded audit: answer-key commitment

This file fixes the machine labels before any auditor starts. The key itself is not repeated here: it is
the results file already committed at `554bc46572decd76ee6b0991dbb6a293133aadb4` on this branch (`research/experiments-v2/e2-public-trace-v03/results/e2_results_v030_20261203.csv`).
analyse_audit.py rebuilds the canonical table from that file and stops if either hash below differs.

## Hashes

- results_file_sha256: `89fee0c3c8af72a7a2febba82d5893b76a86713b6fc547c0d13dbcb75a2bc710`
- results_file_git_blob_sha1: `ba7dada3cb4107ec228c3ceef7cfed07ac43f0bd`
- canonical_machine_label_table_sha256: `f318fc0310703a3ae207216c3524c2ff660d6bc597b94b1568043bc62b0a4da2`
- frozen_site_list_sha256: `61aeef3df96135b29593bf31d8742fb467770e88baf2ee9e66067424ead21afb`
- freeze_txt_sha256: `a119e35cde5df2230bcaa0415899920bf10625237acc34127f908818a577362d`
- sheet_1_blank_sha256: `20620564f2aab13d90cc8b4024bab99f999ec30fa79430e8bfd160833ebedfb6`
- sheet_2_blank_sha256: `a38982fd91ec823a4a22545ccc62d574884141aa6694639cb4bbcbd35637f482`

## Canonical machine-label table (definition)

- Source rows: `in_analysis_set == True` and predicate in {cra-13-cvd, gdpr-13, gdpr-37}.
- Rows: 240 (80 sites x 3 predicates). Columns, in order: `site_id, host, entry_url, predicate, method_result, outcome_strict, outcome_asrun_broad, evidence_url`.
- `site_id` = `<stratum>/<role>/<order, 3 digits>`; rows sorted by (site_id, predicate).
- UTF-8, comma-separated, minimal quoting (Python csv), `\n` line ends, header row first.
- Labels used for scoring: `outcome_strict` (primary); `outcome_asrun_broad` (sensitivity S3 only).

| predicate | DETECTED | NOT_DETECTED_BY_METHOD | UNREACHABLE | BLOCKED |
|---|---|---|---|---|
| cra-13-cvd | 17 | 52 | 1 | 10 |
| gdpr-13 | 23 | 50 | 0 | 7 |
| gdpr-37 | 24 | 50 | 0 | 6 |

## Sheet order

- Each blank sheet lists the 80 sites sorted by site_id, then shuffled with Python `random.Random(seed).shuffle`.
- sheet 1 seed: 202612051; sheet 2 seed: 202612052.
- `site_key` = `S` + first 8 hex of sha256(`e2-audit-v1|` + site_id). It hides stratum and reserve status.
- Rebuild and compare: `python3 make_packet.py --check`.

The time of this commitment is the GitHub commit time of the commit that adds this file; no audit may start
before it.
