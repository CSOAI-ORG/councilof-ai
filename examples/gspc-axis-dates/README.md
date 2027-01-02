# Recompute GSPC measurement ages

This standalone reader checks whether the full board reports internally consistent dates. Use it alongside the summary reader to find a wrong date or duplicated axis that a balanced total can hide. No model, credentials, signing key or project installation is required.

Run in this directory with Python 3.10+ and curl. Only curl uses the network.

```sh
python3 test_age.py
day=$(date -u +%F)
curl -fsS --max-time 20 https://councilof.ai/mcp/free \
  -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"board_totals","arguments":{"detail":"full"}}}' \
  -o capture.sse && python3 audit.py capture.sse "$day" > report.json && cat report.json
```

For an offline rerun supply the original UTC capture date. If midnight intervenes, capture again. Compare reports only for the same board and date. Keep captures separate from source control.

The report sorts by age and then axis. The local review queue includes observations at least 89 days old and all dates that only give a lower bound on age. A minimum at or below 90 cannot rule out an older observation, so over_90 is null for those cases. A 90-day review threshold is a local example. The board sets no expiry policy.

The reader requires one dated row per measured axis. Missing dates, inconsistent ages, duplicate names, unexpected precision or a capture-day mismatch stop the run. Supported input is one JSON response or one single-line SSE data frame. A consistent response can still be inaccurate. This check establishes neither authenticity nor model separation.

## Repeatability

On 20 December 2026 two ARM64 Macs fetched the public record separately. Both host readers and a network-disabled Python 3.12 container replaying the second capture produced the same report SHA-256 including the final LF.

`04e6f299848acfb42c9ee962ae7bce6c4cf25d4ec73bfb16c2d86254b679853a`

The three age ranges contained 8, 12 and 14 rows. The result describes one day. The same operator controlled all environments. Independent reproduction remains open. For a discrepancy, report the revision, UTC date, runtime and differing field in the [integration discussion](https://github.com/CSOAI-ORG/councilof-ai/discussions/2398). Omit private logs.
