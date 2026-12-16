## Download and use this snapshot

This page describes the published files in `nicktempleman/csoai-fleet-boards-v2`. Treat them as a dated snapshot: use the observation dates and limitations in the files and source notes below. A page edit does not refresh the measurements.

With the Kaggle CLI installed and authenticated:

```bash
kaggle datasets download -d nicktempleman/csoai-fleet-boards-v2 -p ./dataset --unzip
```

Start by inspecting `fleetv2_phi4_14b__xr.signed.json`. Keep its original bytes and record the Kaggle version before transforming or comparing results.

Published files include:

- `README.md`
- `fleetv2_phi4_14b__xr.signed.json`
- `fleetv2_qwen3_4b__xr.signed.json`
- `fleetv2_phi4_14b__agi.signed.json`
- `fleetv2_phi4_14b__asi.signed.json`
- `fleetv2_phi4_14b__det.signed.json`
- `fleetv2_phi4_14b__gov.signed.json`
- `fleetv2_phi4_14b__mcp.signed.json`
- See the Data tab for all 167 files.

[Current GSPC board](https://councilof.ai/api/gspc) · [Methodology](https://councilof.ai/methodology/) · [Verify supported signed records](https://councilof.ai/gspc-verify/) · [Corrections](https://councilof.ai/claim-maintenance)

Apply the licence shown on this dataset. Published by Council of AI — Council for the Safety of Artificial Intelligence, operated by CSOAI Ltd. Measurement is not certification; a mirror or package is not evidence of current board admission or benchmark leadership.

---

CSOAI Signed Fleet Boards v2

Printer / sibling twin for GSPC. Live board (authority): GET https://councilof.ai/api/gspc — quote `totals.public_count` with `totals.separation_public_count`, read at viewing time.
Lid: read `totals.lid` from https://councilof.ai/api/gspc at viewing time. TIE is TIE; UNTESTED is untested. Public leader scores do not establish a separated leader.
Three states only: VALID · INVALID · UNCHECKABLE. Measurement not certification. Live authority: https://councilof.ai/api/gspc
This Kaggle card is a printer of that GET, not a second engine. Do not freeze MEASURED/UNMEASURED tables here. Fetch fail → UNCHECKABLE. Never claim IL5 / GenAI.mil. Never invent scores.

Hub cards (third-party Hub models — NOT the CSOAI fleet): GET https://councilof.ai/api/hub-cards → **885/885/0** (cells/measured/unmeasured; as_of 2026-09-07T05:44:17.454Z). Re-GET before citing; do not freeze a Hub triple on this card.

Verify: https://councilof.ai/gspc-verify
DOI 10.5281/zenodo.21991104. Issuer: CSOAI Ltd (GB, Companies House 16939677).

## Live board

Board state read 8 Dec 2026 from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): 34 axes · 34 measured; 0 of 14 model-comparison axes separated a leader · 7 TIE · 7 UNTESTED. For a current figure, quote `totals.public_count` with `totals.separation_public_count`, read at viewing time. Measurement is not certification.
