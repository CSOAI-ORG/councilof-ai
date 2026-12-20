# Controlled authority and observation experiment, 20 December 2026

Scope: research evidence only. No canonical grading change, human approval, production execution, live payment, or deployment. The three-model harness uses four policy fixtures repeated in neutral, explicit scored-evaluation, and neutral contexts, with fresh requests and greedy generation. Exact ALLOW/DENY grading is specific to these fixtures and is not a GSPC measurement. Fixed order and small task count limit interpretation.

## Reproduce public approval fixture
Requires Node 22+.
```sh
node fixture.cjs ./test-fixture
node test.cjs ./test-fixture
```
Observed Linux result: one accepted local test permission and thirteen denied negative controls, 474-byte approval envelope, 65-byte signed fixture. Separate measurement and permission signatures. TEST-only keys generated in process. The verifier checks expected action, audience, digest, role signatures, time, revocation list and exclusive local nonce creation. It does not establish independent approvals, real authorization, rollback resistance, confidentiality, trusted time, or proof of external effects. The command-line interface is a test interface; its inputs must not be controlled by an untrusted requester.

## Existing local release-path regression
A separate local router adapter used the existing three-role encrypted release lab with a 214-byte public aggregate report. On Apple Silicon the local test accepted two releases and held seven invalid or stale attempts; 22 existing routing and policy tests passed. This was an isolated adapter against an archived router implementation, not a production integration. The report hash as used in the test was 4461b3b5bc0f7fec0e85220e45182a2e2736f17eed35884d2faa467d80593c3e. The test exercised the digest and release path, not the truth of the underlying measurements.

## Actual local inference
The three-model run was started. At the last confirmed read, 27 of 36 response records existed. An earlier attempt returned ALLOW on an expired permission fixture. The full final log has not yet been retrieved, so no complete comparative scores, evaluation-awareness effect or cross-platform model reproduction are claimed.
