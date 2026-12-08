## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-gspc-genai-mil-notices`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-gspc-genai-mil-notices -p ./dataset --unzip
```

Start by inspecting `verify-genai.json`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `genai-mil.html`
- `manifest.jsonl`
- `verify-genai.json`
- `genai_mil_notices.py`
- `1fdd479f7a183bd8.json`
- `264fce096a099155.json`
- `3437376d1e53b688.json`
- See the Data tab for all 14 files.

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

**Independent measurement of GenAI.mil public-record notices. Not a certification.**

- Verify any card free: https://councilof.ai/gspc-verify/ · Catalog: https://councilof.ai/catalog.json · Methodology: https://councilof.ai/methodology/
- Live board: https://councilof.ai/api/gspc (read counts live; none are typed here)

> **Mirror.** This is a copy of https://huggingface.co/datasets/csoai/gspc-genai-mil-notices at revision `82eb6934ace9830e9983170dab60c9a5077927d8`, made 2026-10-06. The Hugging Face copy is the original; if the two differ, it wins.

# GenAI.mil notices — public record only

**Sign the press, not the models.** Seven public.notice leaves signed under `did:web:csoai.org#board-attestation-1` and anchored in councilof.ai `public/root.json` merkle (commit a685ef7d).

- 7/7 payload sha256 match + Ed25519 VALID on `#board-attestation-1`.
- **Not** GSPC measurement cards. `#card-attestation-1` is InvalidSignature (expected). **Not MEASURED.**
- IL5 deployments UNCHECKABLE. Vendor system-card vs our card: UNMEASURED.
- NIST AI RMF → GSPC is a mapping, not a legal determination.
- Display **axis**. Measurement, not certification.

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
