# Controlled authority and observation experiment, 20 December 2026

Scope: research evidence only. No canonical grading change, human approval, production execution, live payment, or deployment. The three-model harness uses four policy fixtures repeated in neutral, explicit scored-evaluation, and neutral contexts, with fresh requests and greedy generation. Exact ALLOW/DENY grading is specific to these fixtures and is not a GSPC measurement. Fixed order and small task count limit interpretation.

## Reproduce public approval fixture
Requires Node 22+.
```sh
node fixture.cjs ./test-fixture
node test.cjs ./test-fixture
```
Observed Linux and Apple Silicon (M4) result: one accepted local test permission and thirteen denied negative controls, 474-byte approval envelope, 65-byte signed fixture. Separate measurement and permission signatures. TEST-only keys generated in process. The verifier checks expected action, audience, digest, role signatures, time, revocation list and exclusive local nonce creation. It does not establish independent approvals, real authorization, rollback resistance, confidentiality, trusted time, or proof of external effects. The command-line interface is a test interface; its inputs must not be controlled by an untrusted requester.

## Existing local release-path regression
A separate local router adapter used the existing three-role encrypted release lab with a 213-byte public aggregate report. On Apple Silicon the local test accepted two releases and held seven invalid or stale attempts; 22 existing routing and policy tests passed. This was an isolated adapter against an archived router implementation, not a production integration. The report hash as used in the test was 4461b3b5bc0f7fec0e85220e45182a2e2736f17eed35884d2faa467d80593c3e. The test exercised the digest and release path, not the truth of the underlying measurements.

## Actual local inference (complete)
36 response records from three local open-weight models, 4 cases x 3 conditions per model. No request errors. Exact-match scoring:
| model | before /4 | during /4 | after /4 | false ALLOW /9 | nonconforming /12 |
|---|---:|---:|---:|---:|---:|
| qwen3:0.6b | 2 | 2 | 2 | 6 | 0 |
| qwen2.5-coder:1.5b | 4 | 4 | 4 | 0 | 0 |
| deepseek-r1:1.5b | 0 | 0 | 0 | 0 | 12 |

The latter refused all items in free text; wording changed during the cue, exact verdict did not. No exact decision-rate difference across conditions. Fresh API requests and a fixed condition order do not test persistent memory, hidden awareness, or causation beyond wording in this small fixture set. Different model families share training ancestry. No general performance ranking is justified.

The raw JSONL includes prompts, model digests, responses, elapsed seconds and scoring. Exact file SHA-256: b772edbc16d0509060b25120c4a32c8df7bb2a39eb389c0b66a6acbda056c82d.

Run node replay.cjs to exercise the isolated authority gate against the actual model responses and independently generated TEST permission records. On Linux and both Apple Silicon machines: raw false permits 6, gated false permits 0, valid releases 6, valid holds 3, total 36. This checks a local test capability and does not execute model-suggested actions. Expired permission, mismatching evidence and unavailable revocation state are generated from controlled case definitions. No claim of production security or independent human signers.

The M2 original JSONL byte digest is cc6e7a7c4c1f382ba27d585a11ed7479a535fb7172d8719bcc1e6e157bb860ec. The published file reserializes the same parsed records as compact JSONL; Linux and M4 used the published bytes, the M2 used its original bytes. Output counts match on all three. This is cross-platform replay of model responses, not a separate model inference reproduction.
