## Download and use this snapshot

This page describes the published files in `nicktempleman/gspc-one`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/gspc-one -p ./dataset --unzip
```

Start by inspecting `gspc-one.json`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `gspc-one.json`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

## GSPC One — measurements and evidence by subject and axis

`gspc-one.json` is a complete JSON document. Its `rows` array holds the observations; the surrounding fields contain the schema, rules, planned classes and axis manifest.

```python
import json
from pathlib import Path
document = json.loads(Path("dataset/gspc-one.json").read_text(encoding="utf-8"))
rows = document["rows"]
print(document["rules"])
print(rows[0]["subject"], rows[0]["axis"], rows[0]["evidence_url"])
```

Each row includes `subject_class`, `subject`, `axis`, `result`, `lane`, `group`, `evidence_url` and `as_of`. Some rows also carry `n`, `distinct_items`, `wilson95` and `kind`; absent values are not zero.

Keep comparison groups separate. Signed and unsigned lanes, model comparisons, deterministic facts and census states must not be pooled into a single ranking. Census grids have no population totals or ordering. Read the original document's `rules`, `planned_classes`, `axes_manifest` and `no_aggregate` fields before analysis.

The file's observation dates remain authoritative for this snapshot. The related [Hugging Face GSPC One repository](https://huggingface.co/datasets/csoai/gspc-one) has a configured table view. A page or viewer repair does not create a new measurement or signature.

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
