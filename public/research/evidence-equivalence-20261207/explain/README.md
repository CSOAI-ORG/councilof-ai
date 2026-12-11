# Controlled evidence explanation, research prototype

This is a derived, read-only human and machine view over actual first-party research reports, not a new Measurement Capsule format, adopted standard, cryptographic signer, model, autonomous executor or deployment. It deliberately reuses the observed research contribution in PR #5367 and the existing Reaction Engine verdicts. The compact view is unsigned; it must not be admitted to the signed trust root or used as authorisation.

## Reproduce

In this directory, with Node 22 or later:
- node build.mjs
- node test.mjs
- node meok-explain.mjs model-replay
- node meok-explain.mjs --stdio

The stdio adapter exposes one bounded read-only MCP tool, explain_observation, with three enumerated subjects. The CLI and JSON-RPC adapter use the same pinned comparison and rendering function as the browser. The source lock pins the exact four reports from Council commit 5f90e7b9c98e0e9ce18c8697eaf038b36377a236; it is a research pin, not an independently authenticated signature. The local tests exercise JSON-RPC initialize, tools/list and tools/call, not an independent MCP host conformance suite.

The projection uses fixed-order UTF-8 JSON and a 3,072-byte bound. Do not describe it as RFC 8785 canonical JSON. A receiver can recompute the exact derived bytes. No raw source is overwritten. A changed source or view fails closed; absence of evidence does not mean agreement. OBSERVE, COMPARE, LIMIT, HOLD and NEXT are descriptive verbs, not executable instructions. NEXT is a proposed next research step, not a mandate. The pin is a frozen historical view, not a live freshness check.

Source reports come from actual OpenShift inference, a historical NIST document comparison, and actual classifier training. Test mutations are negative controls, not real incidents or additional observations. All three reports remain ACCEPTANCE_INCOMPLETE; the routing model remains below the majority baseline.

## Integration

Use this as an informative rendering adapter for existing measurement and claim-maintenance carriers. A separately authenticated relying party must still resolve source identity, compare subject and method, check signatures and current validity, and independently verify effect. No production MEOK hub, GSPC board, corrections ledger, signing key, x402 route or other live workload is modified by this directory. Production use requires the existing release/signing gates.
