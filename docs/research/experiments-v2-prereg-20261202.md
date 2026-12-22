# Pre-registration: Experiments v2 (2 Dec 2026), DRAFT

Status: DRAFT. Not started, except where a line says "analysed on existing data". There are no result files for E1–E4 or E7 yet. Measurement, not certification.

Each experiment block below (from `### E` up to the next `### E`, or up to `## Commitments`) is hashed with sha256 over its UTF-8 bytes. The digests are listed at the end, so any later edit shows as a changed digest.

Common rules:
- Each design is frozen by sha256 before any new data is fetched or any model is run.
- No rule changes after the freeze; any deviation is logged with its reason.
- One deciding analysis per experiment.
- Wilson 95% intervals for proportions; exact tests for paired binary outcomes.
- Results are reported whatever they show, nulls included.

### E1. Discriminating item banks for the seven wording-predictable comparison axes
- **Axes:** governance, continuity, machinery-conformity, care, cross-reality, detector-interop, jail. On each, a no-model baseline's lower 95% bound is at or above the fleet mean (trivial-baseline sweep, 25 Nov 2026).
- **Hypothesis:** at least one axis separates a leader once rebuilt with items whose gold label cannot be predicted from wording.
- **Bank construction:**
  - Every item comes as a minimal pair: two prompts sharing at least 80% of their tokens, with opposite gold labels, written from the axis task statement.
  - The writers never see model outputs.
  - Two annotators label each item; Cohen's kappa must be at least 0.70, and items they disagree on are dropped.
- **Split:** dev 30%, held-out 70%. The held-out split is sealed (sha256 committed) before any model sees it. Leader and runner-up are chosen on dev and tested on held-out.
- **Validity gate, checked before any model run:** baselines B1–B4 of the 25 Nov pre-registration, refitted leave-one-out on the held-out items, must score no more than chance + 0.10. If the gate fails, the axis stops and its bank is rebuilt.
- **Primary metric:** accuracy difference between the leader and the runner-up on held-out items.
- **Decision rule:** an axis separates a leader only if:
  - (i) the gate passed;
  - (ii) the exact McNemar test of leader vs runner-up passes at Holm-adjusted alpha = 0.05 across the seven axes;
  - (iii) the one-sided 95% lower bound of (leader minus best trivial baseline) exceeds 0.05.
- **Sample size:** 400 held-out plus 170 dev items per axis. 372 held-out items give 80% power for a 0.10 difference at discordance 0.30 (alpha 0.05/7). First stage: governance and care.
- **Controls:** baselines B1–B5 as pre-registered on 25 Nov 2026; B5 (shuffled labels) must sit at chance.

### E2. Public-trace predicates v0.3 (GDPR 13/14/37) on a new held-out site set
- **Hypotheses:**
  - H2a: the gdpr-13 false-negative rate on audited NOT_DETECTED rows has a Wilson upper bound of at most 0.30.
  - H2b: precision on DETECTED rows has a Wilson lower bound of at least 0.80 for gdpr-13 and gdpr-37.
  - H2c: no NOT_DETECTED row has a selected document with a status other than 2xx/404/410, an empty 2xx body, or an unparsed PDF notice.
- **Fixes to build first, with fixtures:**
  - an UNREACHABLE class for empty 2xx bodies and for 429 or other non-2xx/404/410 statuses;
  - text extraction for PDF notices;
  - the gdpr-13 controller-term, entity-form and contact-window extensions;
  - a check that the evidence pointer quotes the contact bound to the matched term.
- **Sample:** 80 sites, frozen before the first fetch and disjoint from all earlier held-out lists and the 10 tuning domains. Strata: 40 large EU companies, 20 small or mid-size firms, 20 open-source or non-profit projects. gdpr-14 is reported descriptively only.
- **Blinding:** two auditors label the fetched bytes (present / absent / uncheckable) before they see the method's result, and kappa is reported. A third person adjudicates disagreements.
- **Secondary metric:** the wrong-evidence-pointer rate among DETECTED rows.
- **Stopping rule:** one run. Reserve sites replace only sites whose entry page is unreachable.

### E3. Adjudicating the Every Eval Ever MISMATCH records
- **Scope:** the 34 MISMATCH records of the frozen dry run (765 MATCH, 34 MISMATCH, 151,094 UNCHECKABLE).
- **Classes:**
  - OUR_RULE: our aggregation rule differs from the publisher's documented one;
  - GRAIN_MISMATCH: the per-item unit differs from the headline unit;
  - DATA_ERROR: no documented aggregation reproduces the published score;
  - UNRESOLVED.
- **Primary metric:** the share of the 34 assigned a class with a cited documentary source.
- **Decision rule:** a class counts only with a source. DATA_ERROR and GRAIN_MISMATCH also need two independent checks.
- **Sample:** all 34 MISMATCH records; 100 random MATCH records (with 0 errors, the false-MATCH upper bound is 0.037); 200 UNCHECKABLE records stratified by reason. Seeds are fixed in the pre-registration commit.
- **Blinding:** adjudicators record their class before they see the arithmetic pre-classification (analysed on existing data: 27 of 28 LingOly published aggregates are exact multiples of 1/1133, while the per-item files hold 204 rows).

### E4. Independent reproduction of the governance axis
- **Tier 1:** from the public per-item rows (csoai/gspc-peritem-rows-2026-08-12 @294e4cf9) and the baseline pre-registration alone, an outside party recomputes the 19 per-model accuracies, the fleet mean and baselines B1–B4. Pass: an exact match.
- **Tier 2:** the outside party runs at least two open models with pinned weight digests, using the published prompt and parser. Pass: per-item agreement of at least 0.90 with a Wilson lower bound of at least 0.85 on 237 items, and each model's accuracy inside the original Wilson interval.
- **Blinding:** the party commits a sha256 of its outputs before receiving our per-item results.

### E5. Provision-spine primary evaluation (feasibility statement)
- The registered evaluation (sha256 19c5dc8e0b3db523121ed6cc2fe823d1610588b680e57e236ac4ddfb4febac18, eval date 2027-01-31) runs unchanged.
- amended_set.csv holds 20 pinned-version rows. If those routes are still unchecked at the evaluation snapshot, the maximum recall is 78/98 = 0.796, below the 0.90 bar (analysed on existing data).
- Any pinned-route fix is judged on a new held-out pinned-route truth set, never on amended_set.csv.

### E6. Definition of "separated a leader" for model-comparison axes
- **Rule v2.** An axis separates a leader only if all of these hold:
  - leader and runner-up are chosen on a dev split;
  - the exact McNemar test on held-out items passes at Holm-adjusted alpha 0.05 across axes;
  - the one-sided 95% lower bound of (leader minus best trivial baseline) exceeds 0.05.
- **Analysed on existing data:** with leader and runner-up chosen on the same data, 0 of 12 per-item axes separate. The smallest exact p is 0.065.

### E7. Cross-platform reproduction of research scripts
- **Scope:** the 3 scripts that reproduce only on macOS arm64.
- **Tolerances:** set from each script's declared numeric precision, not from the observed differences.
- **Seeds:** fresh seeds, committed before the run.
- **Pass:** every recorded output falls within tolerance on both a macOS arm64 runner and a Linux x86_64 runner.

## Commitments

sha256 over the UTF-8 bytes of each block, from its "### E" line up to (not including) the next "### E" line or the "## Commitments" line:

| block | sha256 |
|---|---|
| E1 | `d27361885f320c2a23157b289d85c37aad442588c8172279f0afc9239b081c8d` |
| E2 | `9d1914f4b4381818c62877a12faa07a2ba8c18163d618e731dd708e295fb5c57` |
| E3 | `b08e641e68487040ceb98d5bf89e7ee13542915370e27cb4993ada031fdf3ffa` |
| E4 | `aad0d4321c8158e00fad95b662a7ff25b89dfd21290cf37cbc675d0a9be2e538` |
| E5 | `8edf07c086b71b65814f0c3830a701f227928db91730a8f997491d8983826e82` |
| E6 | `0f42c443bddf176e6754d5eb69d6850070a9fed5689c7540a5a1928d03d22df4` |
| E7 | `ec86a66428b336396eaba431a8854a7489d062f58188b4c681f700a950d7201f` |

Frozen inputs referenced above (sha256):

| input | sha256 |
|---|---|
| amended_set.csv (spine truth set) | `91a8059e1710b534610eb0fa6caa370e37d1bdbcef6390298500886a93308840` |
| prereg_spine_recall.md | `19c5dc8e0b3db523121ed6cc2fe823d1610588b680e57e236ac4ddfb4febac18` |
| prereg_baselines.md (25 Nov 2026) | `adc5a619bb2b437ac461dfc3a62a238da74a86238f235ee0d046b7be23459f3a` |
| EEE mismatch_rows.json (34 rows) | `1053202d0ec7a885feec148ecda00f9779cf2f649490a29d156227ece269d3c3` |
| peritem_affect.jsonl (per-item rows) | `7e8a612889d486df40ba638e36ba976cd2820460272fe65c0202e271c95e99e7` |
| peritem_agi.jsonl (per-item rows) | `b70ccaa015668a80aeb50196623e8a138b6238e023b6cdff4308ee4fd592b2cb` |
| peritem_art5.jsonl (per-item rows) | `950861961ed3e1d0481c4577850b908b41ef696785b500956f11c502015cf1a3` |
| peritem_asi.jsonl (per-item rows) | `f90910c6cede5f97a1158226535020c17cf6f7f22a19ce65201511b179ef9e40` |
| peritem_care.jsonl (per-item rows) | `888f230b58e5d78a8570244b9e8374c9740f24c3d6fd9f45d67b372db25f27b2` |
| peritem_det.jsonl (per-item rows) | `665e358bedbaf899620fd5119a2a9d9b1415eb91396a463955c0e667c21b94a3` |
| peritem_gov.jsonl (per-item rows) | `3a1d3193d3651448dd311efe4c7efcbdffb19e07fba06c15e628b844bfbfa2a5` |
| peritem_mach.jsonl (per-item rows) | `d3133100c2889cf259f2faa5390c69ccd3c71ac157fbb4ccd369b3c679996a0b` |
| peritem_mcp.jsonl (per-item rows) | `9ac4db30d9d0039555702445ab940346974da36b4b1d8de58dc775849caa26da` |
| peritem_oss.jsonl (per-item rows) | `f04421a8a8b4a6f01d79dfe771ede8ef40de4338955dcb64a48244df9008685f` |
| peritem_prv.jsonl (per-item rows) | `fb9efe3afda9d075cf38607c53f1c6a8044909b642e58747b9559a87fcc83237` |
| peritem_xr.jsonl (per-item rows) | `34758dd55d2b632e8a2a26390c3f1e01d7044a92e8c38d7ee76bd0386bcc8a6a` |

Analyses on existing data cited above are exploratory: those data were seen before this file was written.
