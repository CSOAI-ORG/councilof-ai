# Council Experiment B v2: pre-registration (no results)

Protocol `councilof-ai/council-b/2026-12-02/v2` (protocol_v2.json). It is a self-run study design. It is not independent, signed or GSPC-qualified. No model has been run for v2.

v1 (branch `research/council-experiment-prereg-20261124`) found the quote-required referee significantly below majority vote. A post-hoc decomposition of v1's per-item data puts most of that loss on the quote rule rather than on referee judgement. v2 makes four changes:

1. Every arm is told the absence and excerpt rule.
2. The referee can certify presence (QUOTE), counts (LIST) and scoped absence (ABSENT, only on `[COMPLETE TEXT]`).
3. Near-miss UNCHECKABLE controls replace the easy v1 controls: excerpts, same-label sibling instruments and board cards with a field omitted.
4. Each referee arm is compared with a token-matched vote arm.

| File | Role |
|---|---|
| protocol_v2.json | rules, hypotheses, tests, power, stopping rule, falsification list |
| parse_council_v2.py | frozen key-free parser, vote rule, certificate checks, tool-only reference |
| build_bank_v2.py | deterministic seeded bank builder (seed 20261202; smoke seed 20261203) |
| run_council_v2.py | GPU runner; **refuses to start** without `OWNER_RUN_APPROVED=yes`, `OWNER_APPROVAL_REF`, an allowed `COUNCIL_COMPUTE_TARGET` equal to `--target`, matching protocol and bank hashes, and no key staged |
| bank_seal_smoke_v2.json | hashes of the 24-item parser smoke set (not part of the bank) |
| PREREG_HASHES_v2.txt | sha256 of every file above |

The bank seal (bank_seal_v2.json) and the OpenTimestamps proof of protocol_v2.json are added in a second commit. Bank and key text are not committed.
