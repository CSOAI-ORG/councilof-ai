# Kaggle metadata bundle (re-rendered 8 Dec 2026, nothing published)

One folder per public dataset of Kaggle user nicktempleman that is in a publishing wave (see
`kaggle_fix_manifest.csv`, column `wave`). Built by `../build_kaggle_batch.py`; see `../README.md`.
- `dataset-metadata.json`: metadata for `kaggle datasets metadata <ref> --update -p <dir>`.
- `live-metadata-at-prep.json`: the live page it was built from (stale guard in `push_kaggle.py`).
- `description.md`: the rendered description, for review.
- `FIELDS.md`, `notebook/`: from the 20 Nov bundle; not uploaded by the workflow.
