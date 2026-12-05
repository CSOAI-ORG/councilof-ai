# @csoai/x402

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
