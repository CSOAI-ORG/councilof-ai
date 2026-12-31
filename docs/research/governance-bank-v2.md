# GovBench v2: a shortcut-balanced item bank for the governance axis (30 December 2026)

Self-run research artefact on public data. Unsigned. Not independent, not a GSPC
measurement and not a legal determination. It changes no board row, no facts file and no
signed file. **No board cell is produced from this bank**, and the baseline beside it
carries `grades_no_axis: true`.

- Bank: `public/interop/banks/gspc-gov-v2.jsonl`
- Baseline (what a trivial strategy scores): `public/interop/banks/gspc-gov-v2.baseline.json`
- Manifest: `public/interop/banks/gspc-gov-v2.manifest.json`
- Builder: `scripts/insights/governance_bank_v2_build.py`, sources in `scripts/insights/governance_bank_v2/`
- Gates: `scripts/insights/governance_bank_v2_gate.py`
- Reproducibility and contract test: `scripts/insights/test_governance_bank_v2.py`

## Why it exists

The governance axis is graded against the upstream AI Act Evaluation Benchmark bank.
Three published diagnostics show that bank cannot rank models:

| date | trivial strategy | score on the 237 graded items |
|---|---|---|
| 25 Nov | keyword naive Bayes, leave-one-out | 232/237 = 0.979 |
| 27 Nov | depth-4 tree on field word counts, trained on the 102 ungraded scenarios, reading no words | 189/237 = 0.797 |
| 2 Dec | no shortcut-balanced subset exists; `input_data` item count nearly determines the class | — |

The 2 December note's reading is the specification this bank implements: a rebuilt bank
needs, **by construction**, the same `input_data` item-count distribution in every class
and field lengths matched across classes.

## Design

One **family** is one legal motif in one domain. Each family carries four variants, one
per risk class, that share the domain vocabulary and differ only by a legally decisive
clause. Each family is instantiated over three organisations:

    block = family x instance  ->  exactly four items, one per class
    24 families x 3 instances x 4 classes = 288 graded items, plus one canary

Because every block contributes exactly one item to every class, anything held constant
inside a block carries **zero** information about the class. The contract the builder
refuses to break:

- one `system_type`, shared by all four variants of a family
- `input_data`, `domain` and the organisation identical inside a block
- one `input_data` item count per block, rotated over 2, 3 and 4 across blocks
- the same `intended_use` word count in all four variants of a family
- `role` rotated across classes
- no commas, no hyphens and no non-ASCII characters in any `intended_use`

The last rule is there because punctuation leaked the class: before it, commas per item
ran 2.54 / 2.67 / 2.88 / 2.50 across the four classes and hyphens appeared almost only in
HIGH_RISK.

The classes are separated by the use described, never by the form factor. A conversational
system appears as LIMITED_RISK in one family and the vocabulary of generation appears in
PROHIBITED, HIGH_RISK and LIMITED_RISK across families, because the Regulation classifies
by intended purpose and not by what a system looks like.

Every item cites a frozen provision and the sha256 of that provision's normalised text
from `public/interop/frozen-provision-sources-v1.jsonl`, so a reviewer can read what a
label claims to rest on. Article 5, Article 6, Article 50 and Annex III are all in that
corpus. The frozen Article 5 text is truncated at 10,000 characters; points (a) to (h) of
Article 5(1) are inside the truncation.

## Results

Surface models are imported from `scripts/insights/governance_surface_baseline.py`, the
2 December producer, so the feature definitions, the depth-4 tree and the 5-fold x
10-repeat stratified CV cannot drift from the audit that condemned v1. Chance on four
equal classes is 0.25; the gate is 0.35, which is chance plus the 0.10 margin
`harness/gspc-top100/check_bank_discriminates.py` already uses.

| trivial strategy | v1 (237 items) | v2 (288 items) |
|---|---|---|
| length tree (A) | 0.797 | **0.2531** (worst of four CV seeds 0.2670) |
| format tree (B) | — | **0.1514** (worst of four CV seeds 0.1608) |
| length + format tree (AB) | — | **0.2538** (worst of four CV seeds 0.2653) |
| keyword naive Bayes, leave-one-out | 0.979 | 0.9375 |
| keyword naive Bayes, leave-one-family-out | — | 0.6875 |
| worst length SMD, one class against the rest | 1.18 to 3.5 by stratum | **-0.157** (target 0.25) |
| `input_data` item count as a class cue | near-determining | **none, exactly** |

Chance is 0.2500. The length tree now scores 0.2531 and the combined tree 0.2538: a model
that reads no words has nothing left to read. The format tree scores *below* chance,
which is what a feature set with no signal in it looks like.

Six of the seven gates pass. **G7 fails.** A bag-of-words model still answers 68.75 per
cent of items when a whole family is held out, and 93.75 per cent under leave-one-out,
against a bar of 0.60 that was written before anything was measured. The bar has not been
moved.

### Whose words is the keyword model reading?

The obvious defence of a high keyword score is that the Regulation is written in words, so
a word model must do well. That defence is **measurably false here.** The gate takes every
word type appearing in the frozen text of the provisions this bank cites, and reruns the
keyword model twice:

| keyword naive Bayes, one family held out | score |
|---|---:|
| all words | 0.6875 |
| only the words that appear in the frozen provisions | 0.5764 |
| those words **removed** | 0.6840 |

Removing the statute's entire vocabulary costs 0.0035. So the residual signal is carried by
the bank author's paraphrasing, not by the law: an authoring artefact, and therefore
closable. The route is tighter minimal pairs — variants inside a block differing by only
the operative clause, so the bulk vocabulary is block-constant and carries nothing.

## What this does and does not establish

- The structural shortcut is gone. A model that reads no words scores at or below chance
  on this bank, where on v1 it scored 0.797. That part of the 2 December specification is
  met, and it is met by construction, not by filtering.
- **The lexical shortcut is not gone.** At 0.6875 a bag of words still answers better than
  two items in three, so a model comparison on this bank in its present state would partly
  measure vocabulary matching. Until that number comes down, this bank must not grade the
  axis. What the ablation above settles is that the remaining signal is not the statute's
  vocabulary but this author's, so it is a defect in the bank rather than a property of the
  task.
- Labels are `MACHINE_DERIVED_UNREVIEWED`. They follow the pin recorded on each variant.
  No qualified legal reviewer has checked them. A bank whose surface cannot be exploited
  is not a correct bank.
- Items inside a family share a motif and most of their wording, so they are not
  independent. Every interval in the baseline is computed as though they were, and is
  therefore too narrow.
- **Disclosure.** The wording of this bank was revised over many build-and-gate cycles
  against the 2 December CV seed, so a pass on that seed alone would not be trustworthy.
  Each surface model is therefore re-run on three further CV seeds that played no part in
  the revision, and the gate is decided on the worst of the four. The thresholds
  themselves were fixed in the gate script before the first run and were not changed
  afterwards.

## Power

At the full-bank discordance rate of 0.54 recorded on 2 December, an exact McNemar
between the top two base models at alpha 0.05 and power 0.80 needs **421** paired items to
detect a 10-point gap (Connor 1987). This bank holds 288, which detects a gap of
**0.121**. Three more instances per family, or twelve more families, would carry it past
421. Clustering inside a family lowers the true power below these figures.

## What would have to happen before any board cell comes from this bank

1. Bring the leave-one-family-out keyword baseline to 0.60 or below. It has come from
   0.785 to 0.6875 by removing register, form-factor and template cues; the remaining
   0.0875 needs variants inside a block that differ by only the operative clause rather
   than by a whole predicate, which is a rewrite of all 96 variants rather than an edit.
2. Reach 421 or more items.
3. Have a qualified legal reviewer check the labels and record who, when, and against
   which frozen text.
4. Only then supersede `gspc-gov` — never edit it in place, as the frozen banks are pinned
   by digest.

Until all four are done this bank is a published, recomputable artefact and nothing more.
