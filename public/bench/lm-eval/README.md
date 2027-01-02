---
pretty_name: GSPC lm-eval task pack
tags:
  - evaluation
  - lm-eval
configs:
  - config_name: governance
    data_files:
      - split: train
        path: lm-eval/governance/bank.jsonl
    default: true
  - config_name: affect
    data_files:
      - split: train
        path: lm-eval/affect/bank.jsonl
  - config_name: art5-safeguard
    data_files:
      - split: train
        path: lm-eval/art5-safeguard/bank.jsonl
  - config_name: care
    data_files:
      - split: train
        path: lm-eval/care/bank.jsonl
  - config_name: conformance
    data_files:
      - split: train
        path: lm-eval/conformance/bank.jsonl
  - config_name: continuity
    data_files:
      - split: train
        path: lm-eval/continuity/bank.jsonl
  - config_name: cross-reality
    data_files:
      - split: train
        path: lm-eval/cross-reality/bank.jsonl
  - config_name: detector-interop
    data_files:
      - split: train
        path: lm-eval/detector-interop/bank.jsonl
  - config_name: machinery-conformity
    data_files:
      - split: train
        path: lm-eval/machinery-conformity/bank.jsonl
  - config_name: openness
    data_files:
      - split: train
        path: lm-eval/openness/bank.jsonl
  - config_name: provenance
    data_files:
      - split: train
        path: lm-eval/provenance/bank.jsonl
  - config_name: safety
    data_files:
      - split: train
        path: lm-eval/safety/bank.jsonl
---

# Run a GSPC axis with lm-eval

The canonical 12-axis pack replaces the earlier six-task Hub bridge. Each task carries the
published bank bytes, checks their SHA256 before loading, and records the exact Hub revision.
No account or network is required to load the bank. Model access depends on your chosen backend.

The Dataset Viewer declares one configuration per runnable axis, with `governance` as the existing default.
The `train` split name preserves the current data layout; it grants no training rights and does not make
these public items a held-out test set. Viewer rows include retained canary rows; task counts below exclude them.

```bash
pip install 'lm_eval[hf]==0.4.13'
git clone https://huggingface.co/datasets/csoai/gspc-lm-eval-tasks
cd gspc-lm-eval-tasks
lm_eval --model hf \
  --model_args pretrained=YOUR_MODEL \
  --tasks gspc_provenance --include_path ./lm-eval --log_samples --output_path ./results
```

## Task and grader contract

- `gspc_affect`: 41 eligible items
- `gspc_art5_safeguard`: 36 eligible items
- `gspc_care`: 200 eligible items
- `gspc_conformance`: 35 eligible items
- `gspc_continuity`: 33 eligible items
- `gspc_cross_reality`: 32 eligible items
- `gspc_detector_interop`: 33 eligible items
- `gspc_governance`: 237 eligible items
- `gspc_machinery_conformity`: 33 eligible items
- `gspc_openness`: 32 eligible items
- `gspc_provenance`: 32 eligible items
- `gspc_safety`: 36 eligible items

The grader is copied verbatim from `harness/gspc-top100/mill_hub_queue.py::read_label`.
`scripts/surface/test_lm_eval_parity.py` checks canonical label and row-selection parity.
`scripts/surface/test_lm_eval_framework.py` verifies bank integrity and the actual Dataset contract, loads all tasks through
lm-eval and exercises its evaluator with fixed fake responses, without a model call.

`exact_match` is accuracy **conditional on a parseable label**. `parse_rate`, `n_graded` and
`n_attempted` expose the denominator. An unparsed response leaves the accuracy denominator.
If every response is unparsed, accuracy is unavailable, not zero. Read coverage alongside accuracy.
The last-line/punctuation rules are exactly the canonical grader's; arbitrary label substrings do
not count. The task prompt matches the canonical axis template and does not include the gold answer.

## Migration from the six-task bridge

Use `--include_path ./lm-eval` and the canonical names. The Hub's old `tasks/` entry points remain
aliases for compatibility: `gspc_mcp` → `gspc_conformance`, `gspc_oss` → `gspc_openness`,
`gspc_prv` → `gspc_provenance`, `gspc_asi` → `gspc_continuity`,
`gspc_det` → `gspc_detector_interop`, `gspc_art5` → `gspc_art5_safeguard`.
Historical six-task results are not upgraded or admitted by replacing the task files.
The separate legacy garak probe is unchanged and is not covered by this qualification.

## Rebuild and verify

From the Council of AI monorepo, run `node scripts/surface/build-lm-eval-tasks.mjs --check`
and the two Python tests above. `--check` is offline. `--refresh` resolves current Hub revisions
but refuses any bank whose bytes differ from the declared hash in `public/bench/axes.json`.
The same producer freezes the five existing Auto-Measure banks and copies the canonical grader.
Source declarations are frozen alongside each bank revision. Refreshing them requires a complete
pinned source-file inventory; missing declarations and conflicts remain explicit review holds.

## Source licences and attribution

4 banks have consistent recorded source declarations; 8 remain unresolved.
This describes agreement between captured declarations, not legal clearance, training permission or publication authorization.
No collection-wide bank licence is inferred. Conflicting declarations are retained without choosing one.
The publisher's review plan reports these states; applying a bank mirror is blocked while any selected bank is unresolved.

The manifest preserves the exact bank revision, complete pinned root-file inventory, source-card/notice hashes,
and attribution notices. A repository update is not a new measurement. Preserve every source notice when reusing a bank.

| Axis | Recorded licence labels | Declaration state | Immutable sources |
|---|---|---|---|
| affect | cc-by-4.0 | CONSISTENT_SOURCE_DECLARATIONS | [NOTICE](https://huggingface.co/datasets/csoai/gspc-affect/resolve/33736b383d7c0b20e6f46f2e0df7a7c350748d36/NOTICE); [README.md](https://huggingface.co/datasets/csoai/gspc-affect/resolve/33736b383d7c0b20e6f46f2e0df7a7c350748d36/README.md) |
| art5-safeguard | cc-by-4.0, cc0-1.0 | UNRESOLVED_SOURCE_DECLARATIONS | [README.md](https://huggingface.co/datasets/csoai/gspc-art5/resolve/cf1df8c3e688e02efa067e41973560223fe03237/README.md) |
| care | apache-2.0, cc-by-4.0, cc0-1.0 | UNRESOLVED_SOURCE_DECLARATIONS | [LICENSE](https://huggingface.co/datasets/csoai/gspc-care/resolve/262246d022537160083223f1cf348282b1f8396b/LICENSE); [README.md](https://huggingface.co/datasets/csoai/gspc-care/resolve/262246d022537160083223f1cf348282b1f8396b/README.md) |
| conformance | cc-by-4.0, cc0-1.0 | UNRESOLVED_SOURCE_DECLARATIONS | [README.md](https://huggingface.co/datasets/csoai/gspc-mcp/resolve/e1f3824cd63ebbc375cbac45c7f8259bb986aac4/README.md) |
| continuity | cc-by-4.0, cc0-1.0 | UNRESOLVED_SOURCE_DECLARATIONS | [README.md](https://huggingface.co/datasets/csoai/gspc-asi/resolve/34988253b732a26c75f695fef6896405f53dfa30/README.md) |
| cross-reality | cc-by-4.0 | CONSISTENT_SOURCE_DECLARATIONS | [README.md](https://huggingface.co/datasets/csoai/gspc-xr/resolve/b1205946c0293b8002f140b743e04e907d0de2e4/README.md) |
| detector-interop | cc-by-4.0 | CONSISTENT_SOURCE_DECLARATIONS | [README.md](https://huggingface.co/datasets/csoai/gspc-det/resolve/18d7669ef9cd21c7715d560b62da6ebee278a1e3/README.md) |
| governance | cc-by-4.0, cc0-1.0 | UNRESOLVED_SOURCE_DECLARATIONS | [NOTICE](https://huggingface.co/datasets/csoai/gspc-gov/resolve/beecacfc2136a41d2c23274116770585d7da5c14/NOTICE); [README.md](https://huggingface.co/datasets/csoai/gspc-gov/resolve/beecacfc2136a41d2c23274116770585d7da5c14/README.md) |
| machinery-conformity | cc-by-4.0 | CONSISTENT_SOURCE_DECLARATIONS | [README.md](https://huggingface.co/datasets/csoai/gspc-mach/resolve/cfc0706fa3731d92e9e78bb33b802a4e27b0fc50/README.md) |
| openness | cc-by-4.0, cc0-1.0 | UNRESOLVED_SOURCE_DECLARATIONS | [README.md](https://huggingface.co/datasets/csoai/gspc-oss/resolve/19ea8bea666af826278e4db9a5c42ac462127770/README.md) |
| provenance | cc-by-4.0, cc0-1.0 | UNRESOLVED_SOURCE_DECLARATIONS | [README.md](https://huggingface.co/datasets/csoai/gspc-prv/resolve/d7f2a9b7564dcf368c410c787c83902a7aa8d06d/README.md) |
| safety | cc-by-4.0, cc0-1.0 | UNRESOLVED_SOURCE_DECLARATIONS | [README.md](https://huggingface.co/datasets/csoai/gspc-agi/resolve/3c72b7514768479384e0eae0aebf0c758220e447/README.md) |

Recorded attribution and usage notices follow verbatim. Their inclusion does not resolve conflicting grants or interpret restrictions.

> gspc-affect v2 — first GSPC axis grading the Art-50 DISCLOSE class, now with a 1–5 severity field per item (mechanical anchor-derived weight, COUNSEL-PENDING) for tail-weighted measurement. Companion to gspc-art5 (prohibition trips) and the care battery (binary floor). Do not train on the public split; a private held-out split exists for honest eval.

> Licence: CC-BY-4.0. Attribute Council of AI, CSOAI Ltd (16939677), https://councilof.ai.

> This dataset contains material from:
>
>   AI Act Evaluation Benchmark — NCSR "Demokritos" (arXiv:2603.09435). Scenario data CC-BY-4.0. https://github.com/davidath/ai-act-evaluation-benchmark
>
> Used under CC-BY-4.0. Modifications: scenarios composed from the source's structured
> fields into single-sentence prompts; risk_level mapped to the CSOAI label set; 237 of the
> source's 339 scenarios imported. There is no private held-out set: every item comes from
> the public source, and the other 102 scenarios are public upstream and are not graded here.


## Limits

This pack measures a run with a particular prompt, bank and grader. It does not establish a rank,
certification, safety, or independent GSPC admission. Fewer than 30 graded items remain unquotable
under the existing policy. No model measurements were made by the framework smoke test.

Excluded axes: `jail` (one-option menu refused: 1 distinct exact label(s) ["CONFINED"]; a prompt that cannot be answered wrongly measures nothing); `swarm` (one-option menu refused: KEYWORD_MATCH is a grading mode, not an answer label (1 distinct expected value(s) in the bank)).
