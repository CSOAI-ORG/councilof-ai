# Check a GSPC release against current H.I.M. review

Use the preflight for one exact artifact and effect. It reads files, returns a JSON status and exits nonzero on HOLD. A successful check establishes a verified review input. It grants no production effect by itself.

```sh
node packages/him-attest/src/check-release.mjs \
  --report current.json --report-sha256 "$RELEASE_CURRENT_REPORT_SHA256" \
  --policy reviewers.json --policy-sha256 "$RELEASE_REVIEWER_POLICY_SHA256" \
  --artifact candidate.bin --route "$RELEASE_CURRENT_ROUTE" --intent publish \
  --decision decision.json
```

The protected caller must resolve the current report and policy pins from release state that the submitted decision cannot change. It must verify the latest state and use the exact verified artifact bytes in the same release operation. The review gate does not supply currentness, atomicity, effect deduplication, a signing quorum, or payment authorisation. Production callers should enable it only after an authorised reviewer and trust policy have been enrolled through the existing process.

Policy schema `csoai.him-reviewer-policy/1` contains `max_age_seconds` and a `reviewers` list. Each reviewer has `key_sha256` (SHA-256 of the Ed25519 SPKI DER), `public_key_pem`, `active` and `scopes`. Each scope binds a `route_id` to one intent, `sign`, `publish` or `deliver`.

A separate authorised signer creates a decision with a `payload` and base64url `signature`. The Ed25519 signature covers the existing H.I.M. canonical JSON bytes of the payload. Payload fields are `schema` (`csoai.him-release-review/1`), `route_id`, `review_input_sha256`, `artifact_sha256`, `policy_sha256`, `reviewer_key_sha256`, `reviewed_at` (UTC ISO-8601 with milliseconds), `intent` and `disposition` (`SIGNED`). A legacy task-only decision cannot satisfy the check.

## Relation to the SAFE profile

The existing [SAFE approval dependency check](../standards/osaia-safe-reverification/test_approval_dependency_binding.py) verifies equality of approval record bytes and the recorded digest. The [authority/effect reference](../standards/osaia-safe-reverification/test_hitl_authority_effect_v0_2.py) checks the timing and scope of a current external authority record. This H.I.M. preflight adds signature and artifact binding for one concrete GSPC operation. The protected caller still owns live authority, currentness and effect enforcement.

## Executed replay

The signed control used an ephemeral test key and the exact earlier and corrected governance handoff snapshots used in #5261. The corrected artifact was the captured OpenShift stdout. Across two dependent routes and three intents, the prior signature verified only against its historical evidence and artifact. Changing the evidence alone or artifact alone returned HOLD in each case. The current snapshot without a human decision returned HOLD. The current snapshot with a current scoped test signature verified. The [captured matrix](gspc-him-release-preflight-2026-12-05.json) records 30 checks. No production reviewer credentials or release effect were used.

Unit tests: `node --test packages/him-attest/test/review-release.test.mjs`.
