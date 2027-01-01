# Check GSPC measurement age from your workflow

One read-only request to the Council of AI free MCP endpoint. No account, API key, model call or wallet. The service receives ordinary request metadata. No local files or prompts are sent.

## Try one route

- **Node 22+** — Download this directory, then run `node board.mjs test` offline and `node board.mjs live` online. A rejected response exits nonzero.
- **n8n** — In a blank workflow choose Import from File, select GSPC.n8n.json, review the HTTP and Code nodes, then Execute Workflow manually. Read Check counts. The workflow starts inactive and contains no schedule or credentials.
- **Postman** — Import GSPC.postman_collection.json, open Read board totals and send. Check Test Results and the Postman console for the summary.

## Interpret the result

Check over90days, undated and missing before reusing a measurement. The fetch time only dates the request. Ties and untested comparisons stay separate. The reader checks internal consistency of the summary. It does not verify a signature, select a model or authorize a decision. For individual records use the [verifier](https://councilof.ai/gspc-verify).

A failure means stop and inspect the response format. This example accepts one JSON response or one single-line SSE data frame. It is a direct HTTP example for this endpoint, not a general MCP client.

## Reproduce or report a difference

The offline fixture uses three fictional slots. Run `node board.mjs build` to regenerate the two imports and `node board.mjs test` to check file parity, synthetic formats and rejection cases. Tests exercise embedded scripts with mock host objects. Native application imports require a separate check.

For an independent rerun, use the same commit in two clients. Compare measured, missing, leaders, ties, untested and over90days within the same board revision. Record client versions, UTC, commit, totals and any difference in the [existing integration discussion](https://github.com/CSOAI-ORG/councilof-ai/discussions/2398). Omit credentials and private logs.
