## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-hub-queue`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-hub-queue -p ./dataset --unzip
```

Start by inspecting `queue.parquet`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `queue.jsonl`
- `SUMMARY.json`
- `queue.parquet`
- `manifest.jsonl`
- `locks/HF2200.lock.json`
- `locks/FLEET-B.lock.json`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/hub-queue at revision `936bc309387766dc70b0443de2a7981a9917af66`, made 2026-09-29. The Hugging Face copy is the original; if the two differ, it wins.

# Hub queue — the census, never a measured count


**In one line:** Popular Hugging Face models, in order of their Hub download count, each marked with whether Council of AI holds a signed measurement of it. Most rows are UNMEASURED. For anyone checking whether a model they use has been measured. The `rank` column is download order, not a judgement of the model.

### Use it

```python
from datasets import load_dataset
ds = load_dataset("csoai/hub-queue", split="train")
print(ds[0])
```

- **Verify a signed card in your browser, free, no account:**

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
