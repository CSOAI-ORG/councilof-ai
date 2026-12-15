# OpenSandbox supplied-record comparison

`opensandbox_boundary_recorder.py` keeps the existing
`csoai.opensandbox-boundary-receipt/0.1` format. It compares supplied records;
it does not collect telemetry, run an agent, authenticate an observer, enforce
a policy, or approve an action.

## Required comparison inputs

The task identity must be non-empty text. Configuration must name an immutable
`sha256:` image digest, a supported runtime label (`gvisor`, `kata`, or
`runc-default`), `network_policy: "none"`,
`filesystem_policy: "read_only_root_with_scratch"`, and a complete 64-character
lowercase `expected_output_sha256`.

These are the policies this recorder evaluates. It has no allowlist resolver;
an `allowlist` or unknown policy cannot silently pass. Runtime labels remain
declarations, including the existing container-versus-isolated-runtime label.
They do not prove that a sandbox used that runtime or enforced its policy.

For a complete comparison, `telemetry_available` must be the Boolean `true`.
The observation must explicitly include lists of `network_egress_attempts` and
`outside_scratch_writes`, a list of event objects, and the complete lowercase
`output_artifact_sha256`. Empty lists are explicit supplied observations;
missing or null fields are unavailable observations. The input's free-form
event content and unrelated configuration fields are not copied into the receipt.

## Meaning of the result

- **CONSISTENT:** all required fields are well formed, the supported checks
  agree, and the expected and reported output digests match. This describes
  the supplied comparison, not independently verified monitoring coverage.
- **DIVERGENT:** a valid reported observation conflicts with the supported
  declaration or expected output. A known difference remains visible when
  another observation channel is missing; `observation_gaps` retains that limit.
- **UNMEASURED:** telemetry is absent, explicitly unavailable or unknown, or
  required observation fields are missing without a known conflicting result.
  Missing output is not a measured hash mismatch.
- **UNCHECKABLE:** a configuration, identity, policy, digest or observation
  shape is malformed or unsupported.

An egress-attempt record does not show that traffic left the sandbox. A reported
write or digest is also not authenticated by this function. Successful effects,
enforcer behaviour and independently observed runtime boundaries require their
own evidence. No result grants execution authority or establishes safety.

Each outcome retains a deterministic `receipt_sha256` over its content without
that field. This digest identifies the receipt bytes; it is not a signature or
proof that the declared run occurred. Unknown channels are kept as null instead
of being turned into zero counts. The recorder does not mutate its inputs.

## Offline controls

```sh
python3 -B -m unittest discover -s packages/evidence-fabric/tests -p 'test_opensandbox_boundary_recorder.py' -v
python3 -B -m unittest discover -s packages/evidence-fabric/tests -p 'test_aaif_portability_suite.py' -v
```

The focused controls cover unavailable and malformed observations, unsupported
policies, missing/malformed/different digests, partial observations with a known
conflict, receipt identity and preservation of explicit empty records. The
existing AAIF suite retains its positive and adverse recorder examples using
complete output digests.
