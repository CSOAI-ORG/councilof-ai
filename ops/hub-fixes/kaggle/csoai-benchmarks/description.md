## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-benchmarks`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-benchmarks -p ./dataset --unzip
```

Start by inspecting `n_eff_kaggle.json`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `n_eff_kaggle.json`
- `hf_eat_latest.json`
- `find_besT_kaggle.json`
- `greenfield_latest.json`
- `honey_miner_report_2026-07-31.json`

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

CSOAI Benchmark Suite - Live Results

Printer / sibling twin for GSPC. Live board (authority): GET https://councilof.ai/api/gspc — quote `totals.public_count` with `totals.separation_public_count`, read at viewing time.
Lid: read `totals.lid` from https://councilof.ai/api/gspc at viewing time. TIE is TIE; UNTESTED is untested. Public leader scores do not establish a separated leader.
Three states only: VALID · INVALID · UNCHECKABLE. Measurement not certification. Live authority: https://councilof.ai/api/gspc
This Kaggle card is a printer of that GET, not a second engine. Do not freeze MEASURED/UNMEASURED tables here. Verify free — fetch fail → UNCHECKABLE. Measurement never certifies. Never claim IL5 / GenAI.mil. Never invent scores.

Verify: https://councilof.ai/gspc-verify
Zenodo DOI 10.5281/zenodo.21991104: UNAVAILABLE since 29 Sep 2026 (Zenodo blocked the CSOAI account; appeal pending; status https://councilof.ai/interop/zenodo-status.json). Cite the served methodology: https://councilof.ai/signed/HOW-TO-VERIFY.md. Issuer: CSOAI Ltd (GB, Companies House 16939677).

Hub cards (third-party Hub models — NOT the CSOAI fleet): GET https://councilof.ai/api/hub-cards → **384/384/0** (cells/measured/unmeasured; re-GET live). Re-GET before citing; never paste stale Hub 856/699/682.

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
