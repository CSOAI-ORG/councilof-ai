# E2 blinded audit packet (DRAFT)

This packet scores three public-trace-predicates 0.3.0 predicates (`cra-13-cvd`, `gdpr-13`, `gdpr-37`) on the fetched bytes of the 80-site E2 analysis set. The reference is two independent human auditors who do not see the machine output.

| file | what it is | who gets it |
|---|---|---|
| AUDIT_PROTOCOL.md | instructions, definitions, independence statement | each auditor and the third reader |
| BUNDLE_MANIFEST.md, BUNDLE_MANIFEST_FILES.csv | sha256 of the two private auditor bundles (fetched bytes of 3 Dec 2026) and of every page in them; the bundles themselves are never committed | analyst |
| auditor_sheet_1_blank.csv | 80 sites, seed 202612051, no machine labels | auditor 1 only |
| auditor_sheet_2_blank.csv | 80 sites, seed 202612052, no machine labels | auditor 2 only |
| ANSWER_KEY_COMMITMENT.md | sha256 of the committed results file and of the canonical machine-label table; sheet seeds and hashes | analyst |
| ANALYSIS_PLAN.md | pre-registered metrics, adjudication rule, decision rule | everyone |
| analyse_audit.py | scoring script (standard library only) | analyst |
| test_analyse_audit.py | unit tests on synthetic sheets, plus checks on the real packet | analyst |
| make_packet.py | rebuilds the sheets and the commitment byte-for-byte (`--check`) | analyst |
| DEVIATIONS.md | log of changes after the audits start | analyst |

**Auditors label the fetched bytes of 3 Dec 2026, not the live sites (owner ruling, 5 Dec 2026).**
- Give each auditor their private bundle (`e2_audit_bundle_auditor_<n>.tar.gz`, held only as a Claude Science artifact), which already contains the protocol and their sheet.
- Do not send them a link to this repository: the machine labels sit in `../results/` on the same public branch.

## Commands

    python3 test_analyse_audit.py -v                   # tests
    python3 make_packet.py --check                     # sheets and commitment unchanged
    python3 analyse_audit.py --sheet-1 A.csv --sheet-2 B.csv --out out/                  # stage 1
    python3 analyse_audit.py --sheet-1 A.csv --sheet-2 B.csv --adjudication adj.csv --out out/   # stage 2

Stage 1 exits with code 3 and withholds machine metrics while adjudication is pending. Exit code 2 means a validation or hash error.

Status: DRAFT, machine output unaudited. Measurement, not certification.
