# Council Reader for macOS

A native SwiftUI reader for the existing Council of AI public board and evidence index.
It uses the official MCP Swift SDK, pinned to **1.0.0**. It creates no backend, measurements,
scores, subscriptions or payment flow.

## Run

Requires macOS 15 or later. Building requires Swift 6.2.3 or later (Xcode/Command Line Tools
26.2 or later), as required by the official MCP SDK. These tools must already be installed
and their license accepted by their owner.

From this directory:

    swift test -c release --jobs 2
    swift run -c release --jobs 2 CouncilReaderCheck --live
    python3 scripts/build_app.py
    open build/CouncilReader.app

For local functional acceptance without release optimization, use
`swift test -c debug --jobs 2` and `python3 scripts/build_app.py --configuration debug`.
That produces the separately identified `build/CouncilReader-Debug.app`; CI continues
to test and package the release configuration.

The build script produces a locally ad-hoc signed app. It is not an App Store release,
Developer ID signed distribution or notarized download. It does not change Gatekeeper.
Dependency licenses and the resolved dependency inventory are included in the app under
`Contents/Resources/ThirdPartyLicenses`.

A compatible built arm64 app can run on another Apple Silicon Mac without that machine
having the build toolchain. Its bundled diagnostic can perform the same bounded live read:

    build/CouncilReader.app/Contents/Helpers/CouncilReaderCheck --live

iOS, iPadOS, watchOS and tvOS interfaces are not implemented.

## What it does

- Reads only `board_totals` and `measurement_index` at `https://councilof.ai/mcp/free`.
- Checks displayed board counts against the returned axis inventory.
- Separates all-axis coverage from the model-comparison subset and its SEPARATED, TIE
  and UNTESTED states. Unknown states fail visibly; they are not zero or ties.
- Retains each axis's evidence date, date precision and any “no later than” date bound.
  Fetching a record again does not renew its measurement.
- Lists published capsule batches and shows source-reported signature/timestamp states.
- Reads a selected original JSON record from Council's published capsule directory.
- Shows a failed refresh explicitly while labeling a previous successful read, if present.

The reader does not independently verify a signature, issue certification, assign a safety
rating, infer global completeness, alter records or call paid tools. Index populations may
overlap. No maximum measurement-age policy is invented.

## Network and privacy

Two fixed free tool calls per refresh and one optional record GET per explicit selection.
The tool allowlist is not user-supplied. There is no sampling, elicitation or model inference.
JSON response bodies and individual MCP messages are capped at 2 MiB; requests have
finite deadlines. The original evidence GET has a 2 MiB total-body cap. No account or key
is required; the app does not read local documents, upload files, install a background
agent, persist records or send telemetry. Ordinary server-side HTTP request logs remain
under the endpoint operator's control.

## Verification

`CouncilReaderCoreTests` uses small **synthetic reader-contract fixtures**, not experimental
measurements. Tests exercise count mismatch, missing dates, unavailable data, distinct
comparison states, tool errors, pending timestamp states, constrained evidence URLs
and lossless original evidence text.
`CouncilReaderCheck --live` uses the same service and parser as the app and emits a scoped
JSON readback. Its source-reported verification fields are not independent verification.

[VERIFICATION.md](VERIFICATION.md) records the dated pre-publication source snapshot.
For a tested revision, use its pull request's Checks, the
[Apple reader workflow runs and artifacts](https://github.com/CSOAI-ORG/councilof-ai/actions/workflows/apple-reader.yml)
and its dated acceptance receipt in the pull request comments. The receipt pins the
source head, CI run, artifact and actual device results. Local build, parser and transport
checks establish reader behavior; they do not measure model-quality improvement.

## Sources

- [Official MCP Swift SDK](https://github.com/modelcontextprotocol/swift-sdk/tree/1.0.0)
- [Swift SDK 1.0 / Tier 1 announcement](https://blog.modelcontextprotocol.io/posts/swift-sdk-tier-1/)
- [Council board](https://councilof.ai/api/gspc)
- [Published capsule index](https://councilof.ai/measurement-capsules/latest.json)
