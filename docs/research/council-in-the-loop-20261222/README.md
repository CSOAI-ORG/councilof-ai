# Council-in-the-loop: evidence, reviewer choice and observed effect

**Draft research baseline.** A quorum can agree which evidence record it accepted; it cannot establish that a person was present or that a real action was authorised. This artifact contains no identities, live credentials, customer data, real approval, live effect, certification or production Byzantine fault-tolerance claim.

## Run

Use Python 3.9+:

    python3 verify.py

The 36 deterministic cases use real ONS excerpt values and synthetic review, approval and effect fields. KYHJ (CPI index: private rentals for housing) Jan 2026 changes from 133.568 to 138.252; WULK (alcohol and tobacco contribution to monthly CPI change) Jan 2019 changes from 0.08 to 0.10. The named CSV editions are local evidence labels, not assertions about the ONS publishing mechanism. Each row pins the archived CSV digest and publisher page; the public pack carries the numeric excerpts, not copies of the full archives.

If you have the four pinned CSVs, run:

    python3 verify.py --sources /path/to/archived-ONS-CSV-files

That additionally checks every exact file hash, series identifier and value against the fixture. Without the files, the output says source bytes were **not** verified in that run. On the M4 and an offline Linux Podman container, both with the four original files, outputs were byte-identical (SHA-256 `e0de13be8a1cffe77b804497d8da407c93ed590b878052f9eaa3aa9fab754cc4` including LF). There were 36 expected dispositions, zero human participants and zero live actions.

These are test inputs about what an evidence record would contain, not a screen capture, measurement of what a person read or actual proof of agency. The equal-evidence views in code are protocol shapes, not deployed user interfaces.

## What is checked separately

- Credential, enrolment record and human confirmation are distinct. Credential alone results in **UNKNOWN_HUMAN_CONFIRMATION**.
- The confirmation binds the presentation and action fingerprints. Hold and reject have to be available; a decision must be explicit and within current scope. The temporal and identity fields in these fixtures are input assertions, not real identity checks.
- Missing or conflicting source evidence cannot become a green decision. A separate observation confirms the exact action and artifact. The verifier holds a mismatched outcome, and keeps missing or self-reported effects unknown.
- A complete synthetic positive is **MATCH_TEST_ONLY**. It is not permission to act. Model routing or later training may learn from review and correction records but cannot inherit their authority.

## Consented human comparison: protocol, not results

Pre-register two presentations of identical source information: full report and exact change plus source/version links. Cross presentation with verified change, unresolved conflict and unchanged control. Conflicting renderings are deliberately constructed test conditions even when based on real source bytes. Do not make conflict a third interface arm.

Use 12 distinct cases per participant, two in each presentation-by-condition cell. Balance presentation order and which matched case appears under each view across participants; no repeats or feedback until participants finish. Give a separate warm-up. If there are not enough distinct matched cases, use a between-participant comparison or report feasibility only. The two source families in this baseline are not by themselves a completed participant task bank.

Decide scoring before recruitment. Primary: correct disposition divided by all assigned cases, with timeout/missing separate and not counted correct. Also report false continuation on unresolved conflict, unnecessary hold for unchanged cases, exact attribution of affected decisions, and decision timing separately from missing cases. For small samples, publish exact counts, paired per-participant differences and uncertainty without treating repeated cases as independent participants. Record optional self-reported clarity, not disability or biometrics. Score a recommendation, not a live authorisation. Participants must consent; collect only minimal private metadata and publish aggregate results. Preserve corrections. Do not claim a safety multiplier.

**Not measured:** real participant performance, human presence, independent BFT liveness, real settlement, legal compliance, or production authorisation.