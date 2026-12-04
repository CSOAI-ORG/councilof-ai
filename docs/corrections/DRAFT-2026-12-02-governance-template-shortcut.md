# DRAFT correction update: the governance bank's labels follow its item template

Status: **DRAFT, HELD. Not published in the ledger.** This draft is not in `functions/api/corrections.ts`. That ledger is Ed25519-signed and `functions/api/corrections.signature.test.ts` requires its signature to be re-issued after any edit, by GitHub OIDC (recipe in the header of `scripts/sign-corrections-ledger.mjs`). So the ledger change below is left for the owner.

The board row's limit already carries the finding. In this pull request, `GOVERNANCE_LIMIT` in `functions/api/_gspc_axes_a.ts` gains one dated addition. It keeps the existing C-2026-1120-02 text word for word. The served `axes[governance].limit`, the row's note, /axis/governance, /axes and the axis-specialist audit all print it.

Owner ask: approve the ledger update below and re-sign the ledger in the same change.

## What was found (2 December 2026, self-run, not independent)

Two self-run, pre-registered audits on public CC-BY-4.0 data, run on one CSOAI-operated Mac:

- 27 November 2026 (protocol sha256 0fef13548024e6384fd7b3a8928b6e1287ce730820ea79cd7495767c935039ed):
  - All 70 PROHIBITED scenarios of the 339 source scenarios list exactly 4 comma-separated `input_data` items, and 98 of 99 MINIMAL_RISK scenarios list exactly 2.
  - A depth-4 tree on four field word counts, trained on the 102 ungraded scenarios, matches 189 of the 237 graded labels (0.797). That is above every graded model on the axis; the row's highest accuracy is 0.700.
  - The 19 graded models' item-level correctness is unrelated to how shortcut-predictable an item is (Spearman rho 0.054, within-class permutation p 0.706). The existing TIE stands.
- 2 December 2026 (protocol sha256 02e6330b4eb4b0c73a08fc3a352ebd3687b4f568665a7d4b6691e449c489f3f0):
  - No `input_data` item count is shared by all four classes, so a four-class matched subset has 0 items.
  - Within-stratum matching failed its balance target. The 18-item fallback still lets the format tree score 0.900 out of fold.
  - No shortcut-balanced subset of the bank could be found. A rebuilt bank needs input counts and field lengths balanced across tiers by construction. About 425 items would be needed to detect a 10-point leader gap; this is a post-hoc estimate.

This sharpens C-2026-1120-02. It does not open a new defect: the existing entry already says the axis cannot be read as a test of applying the Act until the bank is rebuilt.

## Proposed ledger change (owner action, then re-sign)

Update entry `C-2026-1120-02` in place in the source of `functions/api/corrections.ts`. Do not add a new id.

1. Append to `open_items`:
   "Added 2026-12-02: a self-run audit found the labels also follow the item template. All 70 PROHIBITED source scenarios list 4 input items and 98 of 99 MINIMAL_RISK list 2. A length-only tree trained on the 102 ungraded scenarios matches 189 of 237, above every graded model on the axis. No shortcut-balanced subset of the bank could be found, so the rebuilt bank must balance input counts and field lengths across tiers by construction (about 425 items, a post-hoc estimate) before this axis can rank models."
2. Append to `evidence`: this file's path on master, and the pull request that adds it.
3. Re-sign the ledger by the recipe in `scripts/sign-corrections-ledger.mjs`, so `corrections.signature.test.ts` reads VALID.
