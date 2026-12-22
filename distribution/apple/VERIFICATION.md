# Pre-publication source snapshot

Snapshot: **2026-12-21T00:58:24Z**. Work started on 2026-12-20.
Prepared source head before publication rebase:
9ff5412a440b16a341466b4a77453b725e15d08d.

This dated record captures source preparation, endpoint transport and the native
acceptance state at that time. For a tested revision, use its pull request's Checks,
the [Apple reader workflow runs and artifacts](https://github.com/CSOAI-ORG/councilof-ai/actions/workflows/apple-reader.yml)
and a later dated acceptance receipt in the pull request comments. That receipt
pins the tested source head, CI run and artifact, actual device results and remaining
limitations without changing the tested source.

## Source and endpoint checks completed by the snapshot

- The official MCP Swift SDK 1.0.0 API and its Swift 6.2.3 minimum were inspected.
- The local build environment reports Apple Silicon, macOS 26.5.1 and Swift 6.2.3.
- A direct initialize request to the free MCP endpoint returned HTTP 200,
  server version 1.5.1 and protocol 2025-06-18. This is transport evidence,
  not an SDK or app readback.
- Scoped source-publication privacy checks passed before preparing publication.
  The configured private-identifier list contained zero entries.
- Source review corrected the SDK request deadline, optional evidence selection,
  original evidence text fidelity and the distinction between per-message limits
  and an evidence total-body limit.

## Native acceptance at the snapshot

| Item | Status |
| --- | --- |
| Release compilation | Not completed locally; CI verification pending |
| Debug compilation | Bounded local attempt incomplete; no successful build claimed |
| Native contract tests | Twelve tests are declared; none had run successfully by the snapshot |
| SDK board and index live read | Not run |
| Original evidence record read through the native client | Not run |
| Packaged app and code-signature verification | Not run |
| Native application launch and window readback | Not run |
| Second Mac runtime check | Not run |
| macOS CI release build and artifact | Workflow prepared; no successful run claimed |

The local release attempt reached the SDK's optimization phase before being stopped.
The subsequent debug attempt used the same pinned dependencies and was also stopped
without reaching a usable reader. Dependency artifacts are retained. Neither attempt
establishes functional success. Later acceptance belongs in the pinned receipt.

The twelve contract tests use small synthetic fixtures. They cover count inconsistency,
missing evidence dates, unavailable data, distinct comparison states, tool error
responses, pending timestamp states, constrained evidence URLs and byte-preserving
UTF-8 evidence text. Invalid encoding, malformed JSON and non-object records are
rejected. They are not measurement experiments.

The reader reports published measurement states. It does not independently verify
signatures, and it does not establish certification, model-quality improvement or global completeness.
