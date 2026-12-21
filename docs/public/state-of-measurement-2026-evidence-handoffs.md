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

**Limits:** This note links public evidence only. It does not establish production containment, legal conformity, an accredited audit, a paid delivery, or that a signature proves factual correctness.
