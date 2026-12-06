# Pinned existing components

These source files are retained unchanged from `CSOAI-ORG/councilof-ai`. `source-lock.json` records each exact source revision and SHA-256. The adapter checks those hashes before use.

- `source_change_handoff.py`: existing source-change projection from open PR 5261, revision `98c613cad6dcfb04901553c423d21e32203a0980`.
- `review-release.mjs`: existing exact-artifact review preflight from open PR 5306, revision `1f9cdcb34f82d154840a258dc9b3e4ad8aa7d445`.
- `human-key.js`: canonical key/canonicalisation helper from master revision `6fe89abccd1d2be91677486ca112d50b159eb676`.
- `evidence_event.py`: canonical `csoai.evidence-event/0.1` builder and validator from that master revision, licensed under Apache 2.0 (`LICENSE-APACHE`).
- `hitl-authority-effect-v0.2.schema.json` and `authority_reference.py`: the existing candidate authority-effect profile and executable temporal reference checker from that master revision. The adapter executes only the unchanged `ts` and `temporal_ok` function ASTs from the reference file, avoiding its test-suite side effects.

The repository's MIT license is retained as `LICENSE-MIT`. Original notices remain in every copied source. The new preflight wrapper and ephemeral-key fixture runner are MIT-licensed adapters. They do not alter the pinned components.

PRs 5261 and 5306 were open and unmerged when pinned on 6 December 2026. Retaining or executing their candidate code does not merge them, activate a public authority service, adopt an operating policy or enrol a human reviewer. Synthetic fixture signatures demonstrate software checks and carry no production authority.
