# Harness X and Layer 0 regulatory evidence

The common Venturi batch writer emits regulatory comparison context for new batches. Every capsule resolves through its frozen provision bindings to the corresponding comparison rows, or to an explicit unmapped state. A mapped provision with no comparable source observation is marked unavailable. Existing signed measurements and capsule preimages are preserved. The existing batch signature binds the batch record digest, including the comparison context.

Supply producer observations with the existing build command:

```sh
python3 packages/venturi-capsule/venturi_capsule.py build --adapter ADAPTER --src SOURCE --out BATCH --regulatory-captures CAPTURES.json
```

The input is `csoai.regulatory-captures/0.1` with `by_provision` indexed by the exact provision ID. Each observation carries the HTTPS source, edition identifier, exact response SHA-256, UTC fetch time, normaliser version and normalised provision SHA-256. Source retrieval, edition selection and extraction must occur upstream. A different normaliser is uncomparable. A matching digest covers only the captured comparison scope and can be partial for a historical length-capped provision.

Harness X reads the full comparison context through its existing portable verifier. Supply an independently trusted board DID document when checking a signed batch offline:

```sh
python3 packages/evidence-fabric/portable_skill_verify.py --artifact BATCH --did did.json
python3 scripts/layer0/regulatory_measurement.py BATCH CAPSULE_ID
```

The Layer 0 command selects a single capsule's comparison after verifying the batch. The verification result concerns the record bindings and comparison logic. Producer observations do not establish source authenticity, current edition, applicable jurisdiction or legal compliance by themselves. The current-law status remains REVIEW_REQUIRED. Any later production admission step must use verified source observations and a scoped applicability determination. An unmapped measurement remains usable as historical or technical evidence within its stated scope.

## Live-source integration replay

On 29 November 2026 the original AI Act Cellar XHTML and the official consolidated version `02024R1689-20260727` were fetched. The existing [pinned article extractor](https://github.com/CSOAI-ORG/eu-ai-act-compliance-mcp/blob/63a22ad28c75a2d7a92ae96c34dcb48b104f95ac/scripts/eurlex_sync.py) and the repository v1 normaliser reproduced the frozen Article 50 anchor from the original edition. The consolidated Article 50 differs, including amended paragraph 7 wording on the treatment of codes of practice. The whole-article comparison routes review and does not say an Article 50(2) marking test changed. The replay used an unsigned integration fixture with UNMEASURED state.

| Field | SHA-256 |
|---|---|
| Frozen Article 50 | `7acac08345151e9d00babc21ffbc91af3768c7043288f3cbbedd3c838e10d22c` |
| Consolidated Cellar XHTML | `5e7719f77e8a606b257dc25958ee3222c4383300a5a34270a5b850a2ce8b8715` |
| Consolidated Article 50, v1 normaliser | `67ce08ff4a81dbd8c81c7b98c9cf9329bb1684d038797eebdc93cf1cd4c21a9a` |

[Consolidated version](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727) · [Official amending act](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32026R1744) · [Cellar discovery and impact routing](https://github.com/CSOAI-ORG/councilof-ai/pull/5039)
