# @csoai/x402

## Install the GitHub release

Install the checked 0.2.1 archive into a consumer project.

```sh
npm install https://github.com/CSOAI-ORG/councilof-ai/releases/download/x402-v0.2.1/csoai-x402-0.2.1.tgz
npx --no-install csoai-x402-compare before.json after.json
```

`csoai-x402-compare` is the command installed by the archive above, not a separate npm package. `@csoai/x402` is not published on npm yet, so `--no-install` stops `npx` from looking it up in the registry.

The [release page](https://github.com/CSOAI-ORG/councilof-ai/releases/tag/x402-v0.2.1) provides the archive and SHA-256 checksum. Registry publication remains unconfirmed as of 14 December 2026. The npm workflow passed validation and then returned `ENEEDAUTH` because publisher authentication was unavailable. The GitHub archive supports installation now. [Recorded npm attempt](https://github.com/CSOAI-ORG/councilof-ai/actions/runs/47592393674)

To reproduce the six retained public responses and five labelled controls with Node 22 or later, run the included example from the installed consumer.

```sh
node node_modules/@csoai/x402/examples/hosted-20261205/replay.mjs
```

The [5 December example](examples/hosted-20261205/README.md) describes the inputs, expected result and byte digests. From a source checkout, the same command is `node examples/hosted-20261205/replay.mjs` in `packages/x402`. Maintainers can publish the exact version through `npm-x402.yml` after registry authentication is configured.

## Measure a declared unpaid HTTP population

Package 0.2.0 adds `@csoai/x402/measurement-profile` and a second offline command. The original 0.1 observation/comparison APIs and their archived replay output are unchanged.

```sh
csoai-x402-observe dataset.json
node node_modules/@csoai/x402/examples/measurement-draft2/replay-retained.mjs
```

A dataset contains `method`, a `population` array of resource URLs, and `captures`. The [synthetic input](examples/measurement-draft2/sample.json) shows the exact format. Each capture explicitly distinguishes an observed absent header from a header the collector could not inspect. The command hashes the exact input bytes and prints separate availability/challenge counts, missing coverage, `terms_source`, inspection states and header/body conflicts.

The method is `x402-http-envelope/draft-2`: one unpaid GET, a declared positive `timeout_ms`, `redirects: "manual"`, `retries: 0`, and explicit `payment_expected`. It runs no request. Import `observeHttp(capture, method)` for one saved exchange or `summarizeHttp(population, captures, method)` for a declared population. The module uses web-standard JavaScript without I/O dependencies.

Exit 0 means a completed measurement with complete coverage; a measured failure can still be present in `failed`. Exit 2 retains incomplete/unknown coverage or a terms conflict for review. Exit 1 means malformed input or invocation. A 404 passes narrow reachability but fails a paid-resource challenge check. A timeout fails reachability while leaving challenge correctness unmeasured. Header-only terms can pass the canonical v2 check; body-only terms cannot supply the canonical header. A conflict is reported separately from the header's core-field readability.

This is a versioned **proposed measurement method**, not an adopted x402 standard. It checks the required core fields, not every scheme, extension, payment flow or usable payment option. `resource_url_matches_request` is a separate exact-equality observation; a core-readable header does not establish request binding. The [reproduction example](examples/measurement-draft2/README.md) reuses six retained 5 December responses and labels every controlled variation. No payment, settlement, delivery or independent customer acceptance is inferred.

## Buyer client outcome

In the source buyer client, `buy({ url, subject, method })` uses an unpaid GET to discover the challenge. Choose the paid method before calling: `GET` is the default, and `POST` is available to callers that know the resource requires it. The client sends the authorization once with redirects disabled.

After submission, a lost response or an HTTP status other than 200 produces `DELIVERY_UNKNOWN`. The returned record includes the authorization nonce, method, amount and observed status. Reconcile that original authorization before calling `buy` again. A separate call can sign a fresh nonce. The client appends records to the local ledger on a best-effort basis, and a process exit can occur before the record is written.

The daily cap counts recorded unknown amounts as exposure, while `daySpent` counts only records marked `BOUGHT`. An HTTP 200 returns the legacy client `BOUGHT` label **only when it contains a recognised positive delivery acknowledgement**; a malformed, empty, error or pending 200 now returns `DELIVERY_UNKNOWN` with the original nonce reserved for reconciliation. `receipt_signature_present` records an unverified signature *claim*; `receipt_signed` remains false until an independent cryptographic receipt verifier actually runs. `settlement_cryptographically_verified`, `delivered_artifact_bytes_verified` and `recipient_acceptance_verified` remain false in this buyer-client observation path. Even a `BOUGHT` label here is **not** evidence of settled funds, an authenticated issuer signature, delivered artifact bytes or acceptance by a real customer. No automatic paid retry on unknown response; durable reconciliation requires separate evidence.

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


## Buyer-response authenticity boundary — included in 0.2.1

The transport response observer `src/receipt-observation.mjs` is deliberately pure and is covered by eight additional negative controls. A response that merely carries `sig_ed25519`, `settlement_state:SETTLED` or an HTTP 200 is **not a verified issuer receipt or settled transfer**. Only a real verifier and recipient witness could establish those facts. A recognised positive HTTP 200 preserves the existing `BOUGHT` transport-success label for compatibility, while `receipt_signed:false` and explicit verification fields prevent a false cryptographic claim. Empty/malformed/error/pending HTTP 200 now stays `DELIVERY_UNKNOWN`, with daily spending exposure counted separately. The 0.2.1 archive packages these merged corrections without changing policy caps, keys, wallets, funds or public payment endpoints. No live payment was made in the release checks. Consumers of `receipt_signed` and the legacy `BOUGHT` label must preserve the verification limits described above.
