## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-gspc-reserve-attestation`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-gspc-reserve-attestation -p ./dataset --unzip
```

Start by inspecting `axis-live.jsonl`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `eval.yaml`
- `skeleton.json`
- `manifest.jsonl`
- `axis-live.jsonl`
- `input-schema.json`
- `coverage-card.json`
- `tui-pack-skeleton.json`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

**Independent measurement of reserve attestations, as facts. Not a certification.**

- Verify any card free: https://councilof.ai/gspc-verify/ · Catalog: https://councilof.ai/catalog.json · Methodology: https://councilof.ai/methodology/
- Live board: https://councilof.ai/api/gspc (read counts live; none are typed here)

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/gspc-reserve-attestation at revision `dce6f8749a13d226137e0a2a3cdca8433442495d`, made 2026-09-29. The Hugging Face copy is the original; if the two differ, it wins.

# GSPC — reserve attestation facts (ReserveFacts)


**In one line:** For the 16 XRPL issuer accounts in the live reader: is third-party reserve-attestation language on a retrieved issuer page? PASS, FAIL or UNCHECKABLE. For stablecoin and tokenised-asset analysts. It grades no issuer.

### Use it

```python
from datasets import load_dataset
ds = load_dataset("csoai/gspc-reserve-attestation", split="train")
print(ds[0])
```

- **Verify a signed card in your browser, free, no account:**

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
