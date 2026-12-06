# @csoai/x402

## Install the GitHub release

Install the checked 0.1.0 archive into a consumer project.

```sh
npm install https://github.com/CSOAI-ORG/councilof-ai/releases/download/x402-v0.1.0/csoai-x402-0.1.0.tgz
npx csoai-x402-compare before.json after.json
```

The [release page](https://github.com/CSOAI-ORG/councilof-ai/releases/tag/x402-v0.1.0) provides the archive and SHA-256 checksum. Registry publication is pending as of 6 December 2026. The npm workflow passed validation and then returned `ENEEDAUTH` because publisher authentication was unavailable. The GitHub archive supports installation now. [Recorded npm attempt](https://github.com/CSOAI-ORG/councilof-ai/actions/runs/47592393674)

To reproduce the six retained public responses and five labelled controls with Node 22 or later, run the included example from the installed consumer.

```sh
node node_modules/@csoai/x402/examples/hosted-20261205/replay.mjs
```

The [5 December example](examples/hosted-20261205/README.md) describes the inputs, expected result and byte digests. From a source checkout, the same command is `node examples/hosted-20261205/replay.mjs` in `packages/x402`. Maintainers can publish the exact version through `npm-x402.yml` after registry authentication is configured.

## Compare two captures before relying on a new offer

Use a copy of this package that includes the comparator. Run the command against two retained JSON files, ordered from earlier to later.

```sh
csoai-x402-compare before.json after.json
```

From the package checkout, `node bin/compare-captures.mjs before.json after.json` runs the same command. Each file contains one object with these fields.

| Field | Saved value |
| --- | --- |
| `url` | Exact request URL. Both captures must name the same URL. |
| `observedAt` | Acquisition time in UTC, ending in `Z`, with optional milliseconds. The second capture must be later. |
| `status` | Integer HTTP status or null if the request produced no response. |
| `paymentRequired` | Raw Base64 `PAYMENT-REQUIRED` header string, or null. |
| `body` | Raw response body text, or null. Use null for both response fields when status is null. |

The command prints JSON. `SAME_CORE_TERMS` and `CORE_TERMS_CHANGED` exit with code 0. Changes list exact prior and current values by option index and field path. `REVIEW_REQUIRED` exits with code 2 and gives reasons, including incomparable URLs or times, unavailable challenges and conflicts between a header and its body. An invalid input file or invocation exits with code 1. A valid header-only offer can be compared. The result records missing body corroboration separately.

Applications can import `compareSavedChallenges(before, after)` from `@csoai/x402/compare-challenges`. The comparison covers the six required header terms in advertised order at the two supplied observation times. Attribution of the capture time, optional extensions, subsequent changes, fulfillment and receipts each require separate evidence.

## Read a saved payment challenge

`@csoai/x402/challenge-observation` reads a captured HTTP exchange and returns a `csoai.x402-challenge-observation/0.1` record. The module performs its work locally using standard ES modules, `atob` and `TextDecoder`.

```js
import { observeChallenge } from '@csoai/x402/challenge-observation';

const observation = observeChallenge({
  url: capture.requestUrl,
  status: capture.httpStatus,
  paymentRequired: capture.paymentRequiredHeader,
  body: capture.responseBodyText,
});
console.log(observation.availability, observation.header.state, observation.parity);
```

Pass the exact request URL, integer HTTP status, raw Base64 `PAYMENT-REQUIRED` header and saved body text. Use `null` for an absent header or body. Use a null status with absent response fields when no response was observed. Retain the original response alongside the result if another receiver will replay it.

| Output | Interpretation |
| --- | --- |
| `availability` | Distinguishes 402, 401/403 access denial, another observed HTTP status and absence of a response. |
| `header.state` | `V2_CORE_READABLE` means version 2, a nonempty resource URL, and one or more options with readable scheme, network, asset, payee, atomic amount and maximum timeout. `FIELD_ISSUES` lists unreadable or missing core fields. `ABSENT` and `UNREADABLE` preserve other outcomes. |
| `header.terms` | Carries the core terms in original option order. Atomic amounts stay decimal strings. The receiver checks for a finite nonnegative timeout and nonempty identifier strings. |
| `resourceUrlMatchesRequest` | Exact string equality between the header’s resource URL and the captured request URL, or null when the header could not be read. |
| `body.state` | Distinguishes an absent body, a JSON object and other content. |
| `parity` | For 402 challenges, compares the version, resource URL, option count and each option’s six required fields in order. Differences identify the field path. `BODY_UNAVAILABLE`, `NO_BODY_CHALLENGE`, `NO_COMPARABLE_HEADER` and `NOT_402` distinguish cases where comparison was unavailable. |

The HTTP transport carries the challenge in the header. A body can contain useful human-readable text or additional properties. This comparison examines decoded core fields. It does not check optional metadata, extensions, signatures, settlement, delivery, service uptime over time, or permission to pay. [x402 v2 specification](https://github.com/x402-foundation/x402/blob/ab40a491a32de8378f86017e680190c52ebb6bfb/specs/x402-specification-v2.md) · [HTTP transport](https://github.com/x402-foundation/x402/blob/ab40a491a32de8378f86017e680190c52ebb6bfb/specs/transports-v2/http.md)
