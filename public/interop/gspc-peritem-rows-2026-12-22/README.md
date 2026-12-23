---
license: cc-by-4.0
pretty_name: GSPC per-item rows, 22 December 2026 refresh
---
# GSPC per-item rows: 22 December 2026 refresh

The per-item rows behind Council of AI's 22 December 2026 re-measurement of 12 GSPC model axes on 15 models. Each row is one model's answer to one frozen bank item: the item, the expected label, the raw reply, the parsed answer and whether it was correct.

- **Files:** 13 row files under `rows/`, listed with their sha256 in `SHA256SUMS`. `MANIFEST.json` gives the row, model and item counts.
- **Same bytes as the lab record:** every row file is byte-identical to the files sealed in lab entry 84 (see `/notes/lab-record-2026-12-22/`). `MANIFEST.json` carries that entry's hash.
- **Not refreshed:** swarm (its bank was retired; the 2026-08-12 file is carried byte-identical), jail (re-run separately, lab entry 80) and effect-binding (a deterministic probe, not a model run).

## Recompute the separation test

```
python3 scripts/gspc_separation_from_rows.py --rows public/interop/gspc-peritem-rows-2026-12-22/rows --json out.json
```

The rule is unchanged from 13 August 2026. The leader is SEPARATED only if an exact McNemar test against the best base model gives p < 0.05; otherwise it is a TIE. Run unchanged on these rows, the producer gives 4 SEPARATED axes (affect, conformance, cross-reality, governance) and TIE on the others.

## Status

These rows are published as evidence. The live board at `GET /api/gspc` still serves the 2026-08-12 record. It moves to this one only when three steps are done: the producer writes a record for these rows, GitHub Actions signs it, and that change is merged. A separation result is a measurement, not a certification or a ranking for sale.
