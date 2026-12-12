## About this dataset

A dated export of the Council of AI public GSPC measurement board. Each row describes one declared axis: what was measured, the evidence type, the published result and its limitations. Use it to explore coverage and inspect evidence in a notebook.

Council of AI is an operating AI measurement and evidence organisation run by CSOAI Ltd. Its [external-use and distribution records](https://councilof.ai/traction/) distinguish documented technical reuse from download counters.

[Explore the interactive board](https://huggingface.co/spaces/csoai/gspc-board) · [Live source JSON](https://councilof.ai/api/gspc) · [Verify a signed record — free](https://councilof.ai/gspc-verify) · [Methodology](https://councilof.ai/methodology/)

### Snapshot at a glance

| Scope and measurement | Evidence types | Leader separation |
|---|---|---|
| **34 slots · 34 measured** | **14 model-comparison axes · 9 deterministic-fact axes** | **0 separated · 7 ties · 7 untested** |

Root snapshot `as_of` `2026-11-21T23:11:50Z` · source board read at `2026-11-22T07:50:33Z`. Separation counts apply only to model-comparison axes; a TIE is not a win.

### This release

34 axes measured · 14 model comparisons: 0 separated · 7 TIE · 7 UNTESTED · 9 fact runs · TIE is TIE · not a certificate.

This is a historical capture, not a new measurement. Use the live board for current state; retain this release for historical analysis.

### Start with the CSV

Download and extract the dataset, then run this beside `gspc-axes.csv` with pandas installed. In a Kaggle notebook, add this dataset and set `csv_path` to its mounted CSV path shown in the Input panel.

```python
from pathlib import Path
import pandas as pd

csv_path = Path("gspc-axes.csv")
axes = pd.read_csv(csv_path)
print(axes[["axis", "kind", "status", "n", "separation"]].to_string(index=False))
print(axes.groupby(["kind", "status"], dropna=False).size())
```

### Files

| File | Purpose |
| --- | --- |
| `gspc-axes.csv`, `gspc-axes.jsonl` | One row per declared axis, with result and source-bank fields |
| `board.json` | Captured source board, unmodified |
| `root.json` | Captured transparency root, unmodified |
| `SNAPSHOT.json` | Capture dates, source hashes, counts and bank observations |
| `check-board.sh` | Recheck the downloaded snapshot locally after inspecting the script |
| `README.md` | Release context and verification instructions |

### Reading the columns

`axis` identifies the measurement question; `family` groups related axes; `kind` distinguishes model comparisons, deterministic facts and declared slots. `status` records whether an axis has evidence. `n` is its published count: inspect the method before comparing counts across axes.

`separation` describes statistical separation when applicable. `public_leader_state` explains whether a leader can be shown; `leader` is a displayable field, not proof of a win. `accuracy` and `fleet_mean` apply only where the source provides them. `dataset`, `dataset_url`, `bank_state` and `bank_rows` describe the evidence source. `bench` and `task` retain the source context. Empty or inapplicable values are not zero.

### Interpretation and limitations

- MEASURED means evidence exists; it does not mean a model won.
- TIE does not establish a separated lead. UNTESTED does not establish separation.
- UNMEASURED marks a coverage gap. Failed retrieval is UNCHECKABLE, never a fabricated zero.
- Do not pool model comparisons and deterministic source facts into one accuracy score.
- Results apply to the recorded system, method, items and date. They do not establish general safety, certification, legal compliance or permission to execute.
- Check signatures where provided, bound intake receipts, admission and current withdrawal status before quoting a card. A valid signature alone is insufficient; derived rows are not individually signed measurements.

### Contribute a review

Explore the [Public Watchdog working groups and document tracker](https://councilof.ai/working-groups/) to find a bounded review task and prepare a contribution. Independent researchers, practitioners and affected people are welcome. Groups are forming; proposals and forum posts do not change measurements or grant authority.

### Verify and cite

Use the [free verifier](https://councilof.ai/gspc-verify) and [verification instructions](https://councilof.ai/signed/HOW-TO-VERIFY.md). Keys resolve via `did:web:csoai.org`: [DID document](https://councilof.ai/.well-known/did.json). Check the [corrections register](https://councilof.ai/corrections/) for later withdrawals or corrections.

![GSPC board](https://councilof.ai/api/badge)

![GSPC living board](https://councilof.ai/badge/board.svg)

Attribute the board export to Council of AI / CSOAI Ltd under CC-BY-4.0. Linked datasets and third-party material retain their own licences. Cite the dataset URL, Kaggle version, capture time and source hashes from `SNAPSHOT.json`. The methodology DOI (10.5281/zenodo.21991104) is a permanent record name; its Zenodo deposit may be UNAVAILABLE at a given time — point-in-time availability: https://councilof.ai/interop/zenodo-status.json.

Issuer: CSOAI Ltd (GB, Companies House 16939677).

spray-fingerprint: 85a08b62be010d9da0d9e52ea0ce38ad9cef568fb1de3d4eda37421f22bc38da

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
