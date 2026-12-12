## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-gspc-cards-mill`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-gspc-cards-mill -p ./dataset --unzip
```

Start by inspecting `card-root-2026-10-12.json`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `card-root-2026-10-12.json`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

**1,479 signed mill cards in the 12 Oct Merkle root.**

This is a separate count. It is never added to the 335 signed GSPC chain cards (card_index) or the 11,529 signed measurement capsules.

Independent measurement. Not a certification.

- Source (exact bytes): https://councilof.ai/interop/card-root-2026-10-12.json · sha256 `6338a5dbd8ea0f4632696383b232dad2c238f63aae51820831bb0683f1663010`
- Merkle root `78425ec497d4270bbcba82d28bcb9ef98183ccf79ceca3cabaaae816e2a3c83d` · as_of 2026-10-12T15:39:10Z
- Current pointer: https://councilof.ai/interop/card-root-latest.json
- Verify any card free: https://councilof.ai/gspc-verify/ · Methodology: https://councilof.ai/methodology/
- Leaf rule: see the `leaf_rule` field in the file.

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
