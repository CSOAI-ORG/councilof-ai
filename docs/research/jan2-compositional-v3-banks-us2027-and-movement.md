# Compositional v3 Interop Banks (`Governance` + `Safety`), Bounded-Budget SPRT Monitoring, and US 2027 State AI Observations

**Date:** 2027-01-02  
**Status:** Self-run diagnostic & deterministic `Capsule-x402 v2` surface record (`grades_no_axis: true`, `not_a_certification: true`).

## 1. Dual Compositional Scope-Contrast v3 Banks (`576` Graded Items + `2` Canaries)

Earlier audits showed two surface-shortcut failure modes across public governance and safety benchmarks:
- Single-clause multi-class banks (`v1` 237 items and `v2` 288 items) allow bag-of-words unigram Naive Bayes classifiers to solve `78.5%` to `97.9%` of items without parsing syntactic scope.
- Legacy 30-item safety and operational interop stubs carried a single label class (`KEYWORD_MATCH`) and zero canary rows.

Both `public/interop/banks/gspc-gov-v3-compositional.jsonl` (`SHA-256: 80ebfdade8477acfbd65ec9084525af0826b6150a4987cbe4ccaf11271d23890`) and `public/interop/banks/gspc-safety-v3-compositional.jsonl` (`SHA-256: ed85a6293ddff92c1e3052b8fd73057c00b26257ec4d2e06a9abc1f44b0e2df3`) apply compositional scope-contrast construction across `24` domain families x `3` instances x `4` risk tiers (`288` graded items + `1` canary each = `576` total graded items):
- Inside every 4-item block, each item states the single actively deployed or invoked operation alongside the three contractually or policy-blocked sibling operations in rotated order.
- Under the unmodified 7-gate acceptance suite (`governance_bank_v2_gate.py`), **both** banks pass **`7/7` gates (`G1..G7`)** with `keyword_nb_loo = 0.0000`, `keyword_nb_lofo <= 0.2500` (4-class chance), `worst_length_smd = 0.0000`, and all depth-4 surface trees (`A`, `B`, `AB`) strictly below `0.17` across all four cross-validation seeds.
- Paired cross-family evaluation (`48` stratified items across `12` agentic safety families) comparing raw compositional prompts against deterministic Scope-AST active-clause extraction improved Alibaba `Qwen3-1.7B` from `13/48` (`27.08%`) to `25/48` (`52.08%`, exact two-sided McNemar `p = 0.004181`) and Google `Gemma-4.6B` from `20/48` (`41.67%`) to `33/48` (`68.75%`, exact two-sided McNemar `p = 0.010622`), cutting cross-family simultaneous errors from `24/48` to `11/48` (`-54.17%`).

## 2. Six Next-Gen `Capsule-x402 v2` Doors & IETF `RFC 10103` Alignment

All six `functions/api/capsule/*` doors enforce path-scoped HTTP `402` discovery challenges, free unsigned `?preview=1` previews, read-before-settle validation, `<= 3 KB` canonical Ed25519 leaf signing (`did:web:csoai.org#board-attestation-1`), and GBP enterprise invoice persistence:
1. `GET /api/capsule/scitt-v03` — SCITT v0.3 measurement & OP-1881 material-change supersession check;
2. `GET /api/capsule/owasp-asi` — OWASP Agentic (`ASI01..ASI10`) and MCP (`MCP01..MCP10`) read-only discovery parity;
3. `GET /api/capsule/hitl-oversight` — EU AI Act Article 14 human-in-the-loop triage and GSPC reviewer competency assembly;
4. `GET /api/capsule/vis4-warrant` — VIS4 four-role separation (`Identity`, `Authority`, `Evidence`, `Oversight`) and post-stop freeze check;
5. `GET /api/capsule/movement-plan` — EU AI Act Article 72 / DORA bounded-budget continuous monitoring & sequential SPRT cue-backoff schedule;
6. `GET /api/capsule/us-state-2027` — Technical artefact-digest and 72-hour critical-incident clock observations across five US state AI regimes effective 1 January 2027 (`CA_CCPA_ADMT`, `CA_SB_942`, `CO_SB_26_189`, `NY_RAISE`, and `IL_SB_315`).

In addition, `GET /.well-known/scitt-configuration` now cites `RFC 10103` (*Supply Chain Integrity, Transparency, and Trust (SCITT) Reference APIs*) alongside `RFC 9943`, maintaining the truthful statement that CSOAI operates no SCITT transparency registration service while verification remains free forever at `/gspc-verify` and `/api/verify`.
