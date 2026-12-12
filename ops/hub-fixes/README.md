# ops/hub-fixes — Hugging Face and Kaggle card batch (re-rendered 8 Dec 2026)

Nothing in this folder has been published. Every task in `.github/workflows/hub-fixes.yml` is a dry run unless
`apply=true` is chosen by hand; Kaggle also needs `confirm_publish=true`. This batch supersedes the 21 Nov bundle
(draft PR #4672): its card-fix blocks were replayed onto the cards that are live today, through the current
generators on master, and its hold markers and push-script guards are carried over.

## How the bundle was built (read-only; re-run before publishing if the board or a card changed)

| step | command (from `ops/hub-fixes/`) | reads | writes |
|---|---|---|---|
| HF cards | `python3 build_card_batch.py` | HF public API, live `README.md` at the current revision, `GET https://councilof.ai/api/gspc` | `hf/bundle/<repo>/README.md`, `README.diff`, `hf/hf_fix_manifest.csv`, `board_at_build.txt` |
| Kaggle metadata | `python3 build_kaggle_batch.py` | Kaggle anonymous metadata + file list (curl, 3 s spacing), the same board | `kaggle/<slug>/dataset-metadata.json`, `live-metadata-at-prep.json`, `description.md`, `kaggle/kaggle_fix_manifest.csv` |
| gates | `bash ops/hub-fixes/gate_bundle.sh` (repo root) | the bundle | nothing; `publication_gate.py --require-ids`, then `brand-gate.mjs` over a text mirror |

HF render order: live README → `scripts/hf/product_cards.py` `render_hf` → `scripts/hf/hf-org-card.py` `clean_card`
(typed counts become the `axis_count_scrub.py` pointer) → a supplement for typed board-count forms
`axis_count_scrub.py` does not yet recognise (same canon pointer; to be upstreamed in a separate PR) → the reviewed
fix spec in `hf/bundle/<repo>/FIXES.json`. Kaggle: live description → `scripts/hf/kaggle_product_cards.py` `render` →
the same supplement.

Merge rules (HF YAML): keys are only **added** when absent (`tags` are unioned). `configs:`, `viewer:`, `license:`,
`base_model:` and the Space `on:` key are never changed, so a viewer block fixed in the 1 Dec cleanup stays byte for
byte. Body additions sit between `<!-- csoai-card-fixes:start -->` and `<!-- csoai-card-fixes:end -->`; a Citation or
Limitations section is skipped when the card already has one; the 21 Nov "Subsets (configs)", "Dataset Viewer" and
`TODO(owner)` placeholder sections are dropped.

Every rendered card and description ends with one dated board line copied verbatim from `GET /api/gspc`:

> Board state read 8 Dec 2026 from GET https://councilof.ai/api/gspc: 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time.

A card is held (no bytes rendered) if its text still carries an internal name, a local path, an undated board count
that differs from the live board, a `TODO(owner)` placeholder, or a string the brand gate rejects.

## What publishing does, exactly

**`hf-card-prs`, `wave=waveN`, `apply=true`**: for each row of `hf/hf_fix_manifest.csv` in that wave, one Hugging Face
**pull request** (never a commit to main) that replaces `README.md` with `hf/bundle/<repo>/README.md`. Nothing else in
the repo changes. Before any write the workflow runs `publication_gate.py --require-ids` on both bundles (fails closed);
`push_hf_prs.py` refuses if the live board differs from `board_at_build.txt`, skips any repo whose live README hash
differs from `live_sha256` (STALE), and skips every `hold-*`, `source-script` and `none` row.

| HF wave | repos | kinds | Hub downloads (sum, 8 Dec) |
|---|---|---|---|
| `wave1` | 25 | 25 dataset | 182,641 |
| `wave2` | 25 | 25 dataset | 1,940 |
| `wave3` | 21 | 3 model, 12 dataset, 6 space | 452 |

**`kaggle-metadata`, `wave=waveN`, `apply=true`, `confirm_publish=true`**: for each dataset in that wave,
`kaggle datasets metadata <ref> --update` with `kaggle/<slug>/dataset-metadata.json`. Kaggle has no pull requests, so
this changes the live page at once. Changed fields: the description (always); keywords, subtitle and sources only where
the live field is empty; file descriptions for files that exist live (no `TODO(owner)` text). Title, licences, update
frequency and collaborators are the live values (licence names in CLI form, e.g. `CC-BY-4.0`), so no owner ruling is
needed; the 21 Nov licence and update-frequency proposals are listed in `deferred_rulings` and are **not** applied.
`push_kaggle.py` refuses on a changed board, skips a dataset whose live page differs from `live-metadata-at-prep.json`,
skips datasets with collaborators, and skips every `hold-*` and `none` row. Notebooks and covers are not used.

| Kaggle wave | datasets | Kaggle downloads (sum, 8 Dec) |
|---|---|---|
| `wave1` | 25 | 4,778 |
| `wave2` | 25 | 1,184 |
| `wave3` | 25 | 562 |
| `wave4` | 25 | 273 |
| `wave5` | 3 | 20 |

## Not in any wave

Hugging Face (244 rows): `hold-brand` 7, `hold-codename` 26, `hold-exposure` 11, `hold-security` 1, `none` 117, `source-script` 11.
- `hold-security`, `hold-exposure`: from #4672, plus `csoai/gspc-boards` and `Nicholastempleman/gspc-master`
  (index-presence, gspc-master, gspc-daily-reports, claim-capture-census, gspc-boards and gspc-estate are all held).
- `hold-codename`: repos whose name or live card text carries internal names (fix specs with such text are removed
  from the bundle; see #4672 history).
- `hold-brand`: live card text rejected by `scripts/brand-gate.mjs` (7 cards).
- `source-script`: cards written by a generator or loop (a Hub PR would be overwritten), now including
  `csoai/agent-interop-census` (daily `agent-interop-census.yml`) and `csoai/x402-settlement-census` (pod loop).
- `none`: unchanged, not public, gated, or no README.

Kaggle (149 rows): `hold-brand` 14, `hold-codename` 3, `hold-review` 4, `hold-security` 1, `none` 24. `none` = 24 datasets that answered HTTP 403 on 8 Dec (not public),
including the 11 mirrors of private HF data deleted on 1 Dec; their folders are removed and must not be re-mirrored.
`hold-review` = file inventory incomplete; `hold-brand` = 14 descriptions with agent directives the brand gate rejects.

## Other tasks (unchanged)
`probe` (token scopes), `collections` and `flagship` are as before; see `collections/` and `flagship/`.
