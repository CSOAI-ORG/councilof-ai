# Reproduce the draft-2 HTTP measurements

This example uses the new offline `measurement-profile` entry from package 0.2.0. It interprets the six original responses already shipped in the [5 December example](../hosted-20261205/README.md). It makes no requests and rewrites no original fixture.

```sh
node node_modules/@csoai/x402/examples/measurement-draft2/replay-retained.mjs
```

From the package checkout, run `node examples/measurement-draft2/replay-retained.mjs`. The script checks the gzip, decompressed input and observer digests before evaluating either wave. Both waves contain three reachable responses, three readable canonical challenges and three agreeing header/body core projections. Six separately labelled controls change a copy of the retained signed-feed response; their errors and unavailable states are synthetic, not new observations of the route.

The acquisition method was an unpaid GET, an 8-second timeout, manual redirects and no retry. The capture dates remain 5 December. Interpretation under a new draft is not a fresh measurement or an outside reproduction. These checks do not establish payment execution, scheme-specific usability, signature validity, delivery or acceptance by a customer.

For a small synthetic population demonstrating incomplete coverage:

```sh
csoai-x402-observe node_modules/@csoai/x402/examples/measurement-draft2/sample.json
```

This command exits 2 deliberately: the timeout leaves one challenge unmeasured. Availability is 3 checked / 1 failed, while challenge correctness is 2 checked / 1 failed / 1 unmeasured. A 404 is an HTTP response, so the reachability and challenge counts differ.

The shared observer is byte-identical to the [draft-2 contribution](https://github.com/CSOAI-ORG/x402/blob/4b6d65e951080de9e94c2529c6f43cfcd29b3a6d/specs/extensions/measurement-profile/draft-2/observe-http.mjs). The upstream proposal remains draft; its original outside review covered the ten draft-1 fixtures. The new Node/Python agreement is a separate implementation check performed by the same operator.
