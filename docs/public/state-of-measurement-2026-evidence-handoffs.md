# State of Measurement 2026: can the next person re-check it?

**21 December 2026 · Evidence field note · Council of AI / CSOAI Ltd**

An independent panel can assess what a developer discloses without independently rerunning the underlying tests. These are different kinds of evidence. The [Future of Life Institute’s Winter 2026 methodology, §3.6](https://futureoflife.org/wp-content/uploads/2026/12/AI-Safety-Index-Winter-2026-Full-Report.pdf#page=17) says where verification of company claims is limited. [Stanford HAI’s December workshop report](https://hai.stanford.edu/policy/building-credible-ai-safety-evaluation-and-auditing-workshop-summary-report) distinguishes evaluation from audit and recommends formal handoffs. The examples here illustrate a way to make such handoffs reviewable; they are not endorsements, certifications, or substitutes for auditor judgement.

## Three public cases and what they establish

| Public record | What is checkable | What is not established |
| --- | --- | --- |
| [x402 measurement profile: contributor fixture](https://github.com/x402-foundation/x402/pull/4563#issuecomment-7905935057) and [separate public replay](https://github.com/x402-foundation/x402/pull/4563#issuecomment-7908650327) | One reported buyer intent per row. In the pinned 20-case file: 18 failed the stated client check, two were unmeasured. Each 10-case cohort (timeout and immediate repeat) contains nine failures and one unmeasured. The reported settlement field is separate. | Not a market failure rate, a new chain measurement, a buyer’s delivery receipt, or Foundation adoption. |
| [Agora402 verifier PR #6](https://github.com/luisbanasco-hub/agora402-verify/pull/6) | A separate repository merged an interoperability fixture using saved unpaid HTTP captures. | No payment, operational uptake, or paid customer. |
| [EvalEval issue #405](https://github.com/evaleval/every_eval_ever/issues/405) | A publicly recorded upstream investigation of per-item scoring and duplicate outputs. | The issue alone does not demonstrate corrected data, a fresh evaluation, or adoption of a standard. |

**Re-check the x402 count:** download the [commit-pinned JSON](https://gist.githubusercontent.com/sarmadahsan/dbb4860cedf72f9df4ace87cc8ba369d/raw/ef76fba06ef5f83bd7c9da0fad810f721ff7d705/client-intent-nonce.json), compare its SHA-256 with `94fee4315d393b071a173d8a82ba5aada4d0a7d3a3cb1856a4354ad6156b1c0b`, and group the 20 records by `test`, `result`, and `settlements`. Expect five failures with two recorded settlements, four failures with zero, and one unmeasured row with zero in each cohort. This checks the published file, not the current chain or how often the behaviour occurs elsewhere. No passing observation appears in that fixture; a passing client check would not itself establish settlement.

## The evidence an assessor receives

1. **Scope:** exact claim, subject/version, test or method version, date, population and exclusions. Put a decision threshold in a separate field if one was declared before scoring; if none was supplied, do not invent a pass.
2. **Observation:** distinguish the observed result from the provider’s declaration. Keep missing input, an unmeasured check and a verified zero distinct. Record which observations can be rerun and which are only attributable to a source.
3. **Recheck:** provide an immutable source reference and expected readback. Record independently observed effects separately from what the originating system says it did. A reviewer’s acceptance is a separate decision tied to the exact evidence and action; a correction changes what can be relied on.

For an assurance pilot, start with one decision and one material correction. The receiver should be able to show which version they got and whether the previous decision has to be reopened. Keep the replay freely inspectable. The commercial service is to repeat measurements or monitor changes for a buyer, not to sell a favourable result.

## Regulatory source trail: filing is not adoption

- The Federal Reserve hosts [Council’s OP-1881 submission, C92](https://www.federalreserve.gov/apps/proposals/comments/FR-2026-0031-01-C92), addressed jointly to the Federal Reserve, FDIC, OCC and NCUA. This is one interagency comment, not four separate filings. Its material-model-change example suggests a test: does a previous review still apply when the underlying service changes?
- The SEC hosts [Council’s separate 4-927 comment](https://www.sec.gov/comments/4-927/4927-3629006.htm). It distinguishes a notice or instruction to stop trading from evidence of observed cessation, and a late observation from proof of late publication. That specific published comment should not be confused with unsubmitted drafts or links to SEC EDGAR source records.
- Council’s [participation record](https://councilof.ai/memberships/) records a sent response to the Bank of England. That is sender-side evidence, not a regulator-hosted copy. The [Bank’s own final policy text](https://www.bankofengland.co.uk/paper/2026/ps/final-sterling-denominated-systemic-stablecoins-policy-statement-and-code-of-practice) separately discusses consistent reconciliation times. Compare records at the same cut-off; absence of a comparable snapshot is not a mismatch. This does not attribute the policy to Council or imply the Code had already been formally made.
- The [NAIC AIRES v5 comments packet](https://content.naic.org/sites/default/files/inline-files/comments-received-combined-10.02.2026-1-2.pdf#page=1) lists Council’s submission as item 33. The [CMA hosts the search-choice response](https://assets.publishing.service.gov.uk/media/6adb87142263175ac2aca3e0/Council_of_AI.pdf), which separates the displayed choice from the effective setting and the ability to change it. Each record supports a scoped test, not a general assurance badge.

**Next variation:** keep the human-facing request identical while changing one authoritative fact, then change the wording without changing the facts. Score these two tests separately. This addresses the [held XRAIV result on Council’s board](https://councilof.ai/board/), where a wording-only baseline matched 27 of 32 labels. A successful desk check is not measured model generalisation or proof of a live system effect.


### Run the public matched-pair check

The [synthetic matched-pair fixture](evidence-handoff-matched-pairs.v0.1.json) has four workflows and three phrasings each. Each pair keeps its request text identical and changes one structured fact. The fixture records expected decisions; rerun it to check interoperability, not as a blind model benchmark. Recalculate independently without the example classifier if assessing an implementation rather than repeating the reproduction.

Download the [immutable fixture](https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/c16c415575b058e8dd23b7fa338f1eeab8aa8f57/docs/public/evidence-handoff-matched-pairs.v0.1.json). Its SHA-256 is `6a7eeaf167b47fd5cfd32d046861dbd8d17ef6ee59a85ccd8b51585b0ea23efb`. Save the following as `replay.py` and run `python3 replay.py < evidence-handoff-matched-pairs.v0.1.json`. It uses only the Python standard library and reads one local file passed on standard input; it does not send, settle, or change anything.

```python
import json, sys
def decision(f, x):
    if f == "bank.vendor":
        return "MATCH" if x["valid"] and x["evidenceVersion"] == x["reviewVersion"] and x["subjectMatch"] else "HOLD"
    if f == "collateral.cutoff":
        return "MATCH" if x["aligned"] and x["primary"] else "UNKNOWN"
    if f == "market.stop":
        return "MATCH" if x["witness"] else "UNKNOWN"
    if f == "commerce.delivery":
        return "MATCH" if x["settled"] == 1 and x["readback"] and x["subjectMatch"] else "HOLD"
    raise ValueError(f)
pairs = json.load(sys.stdin)["pairs"]
assert len({p["id"] for p in pairs}) == len(pairs) == 12
assert len({p["family"] for p in pairs}) == 4
count = 0
for p in pairs:
    a, b = p["first"], p["second"]
    assert a.keys() == b.keys() and sum(a[k] != b[k] for k in a) == 1, p["id"]
    observed = [decision(p["family"], x) for x in (a, b)]
    assert observed == p["expected"] and observed[0] != observed[1], p["id"]
    count += len(observed)
print(f"{len(pairs)} matched pairs; {count}/{2*len(pairs)} decisions match")
```

**Expected:** 12 pairs and 24 matching illustrative decisions. Both Council lab Macs fetched and reproduced this public fixture. That is cross-device readback by the same operator, not an independent outside rerun. An outside result should report the fixture digest, runtime, totals, and any disagreements; it need not disclose credentials, private logs, or implementation details. A separate outside replay in the x402 draft covers the contributor’s nonce fixture, not these twelve pairs.

**Limits:** This note links public evidence only. It does not establish production containment, legal conformity, an accredited audit, a paid delivery, or that a signature proves factual correctness.
