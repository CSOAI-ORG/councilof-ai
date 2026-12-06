# Mapping the 16 November x402 census

**Council reproduced the reviewer’s native 462/950 result from the published signed host rows.** On the same 1,521-host population, the strict draft-2 result is **0 checked, 0 measured failures and 1,521 unmeasured** for each of availability and canonical challenge correctness. No historical capture qualifies under that acquisition method. This is Council’s offline reanalysis on 6 December. The reviewer’s last recorded statement here remains an offer to do their own mapping. [Published reviewer statement](https://github.com/x402-foundation/x402/pull/4563#issuecomment-7334838422) · [Author’s agreement table](https://github.com/meloliva14/x402-measure/blob/5ed60e00c3da3e5801532032c6c902a15eb684b9/agreement_2026-11.md)

## Source and permission

Melchiorre Oliva published the observation file, its detached signature, the public key, the target list, collector code and a script inviting readers to reproduce the figures. All were accessible at the same immutable repository revision. The README designates the repository MIT and the copyright notice covers software and associated documentation. We verified the supplied facts by reading the publicly offered files offline. This research packet contains Council’s original code, derived counts and synthetic example. It includes no copy of the author’s original dataset, target URLs or third-party HTTP content. A separate dataset-specific or third-party payload redistribution licence was not located in the pinned tree. Any later distribution of substantial source materials must preserve applicable notices and check the scope for that material. [November snapshot](https://github.com/meloliva14/x402-measure/tree/5ed60e00c3da3e5801532032c6c902a15eb684b9/snapshots/2026-11-16) · [Author’s replay method](https://github.com/meloliva14/x402-measure/blob/5ed60e00c3da3e5801532032c6c902a15eb684b9/agreement_ourside.py) · [MIT notice](https://github.com/meloliva14/x402-measure/blob/5ed60e00c3da3e5801532032c6c902a15eb684b9/LICENSE)

The 721,418-byte observation file has SHA-256 `1ff4ad46d1b98bc127169e12d79ca88736ad251aa4d35004ede4a026062329e1`. Its Ed25519 signature verified against the separately pinned repository key. A one-byte change failed signature verification. The target file matched its signed hash and all 1,521 host/URL pairs, including 1,521 distinct URLs. The signed method and collector file digests matched their actual bytes. The target list dates from 26 July 2026 at 15:18:30 UTC. The census ran on 16 November from 00:09:35 to 00:12:56 UTC. This establishes the preserved bytes and their published signing key.

## What can be recovered

| Source-native observation | Offline recount |
|---|---:|
| Published verdict counts across the 1,521 host rows | 950 OK, 299 NO_402, 171 UNREACHABLE, 75 V1, 15 NON_EVM, 11 BLOCKED |
| Source reports an answer under its full policy | 1,350/1,521 |
| Among 950 OK rows, two native body categories counted by the author | 414 V1_NO_ACCEPTS + 48 V1_NO_BODY = **462/950 (48.6%)** |
| Other native body categories within those 950 | 231 V1_OK + 257 V1_UNREADABLE |
| Signed trace groups | 792 one-attempt GET-only, 557 one-attempt GET/POST, 172 with two attempts |
| Reported GET-status 404 in the retained attempt | 203/1,521, with 171 GET-status fields unavailable |
| Final HTTP 404 among native NO_402 rows | 96/1,521 hosts, or 96/299 NO_402 rows |

The two 404 counts describe different points in the author’s method. A GET can lead to a POST and the final classification can change. The 462 rows are author-defined categories for a v1 body reader within the author's v2 OK cohort. This calculation provides no 462-row set of captured canonical raw headers. The snapshot stores derived JSON verdicts, notes and traces. It does not store raw response envelopes.

## Field mapping

| Input a strict importer needs | What the signed archive supplies | Import rule |
|---|---|---|
| Population and resource identifier | Pinned host/URL pairs and count | Retain all 1,521 resource URLs. Preserve the original host-unit selection and July collection date. |
| Unique attempt, unpaid GET, manual redirect handling, timeout and zero retry | Actual collector used 20-second fetch timeout, allowed redirects, fallback POST and immediate retry. Each row records attempt count, answering verb and request count. It lacks a redirect-hop trace. | The 792 single-GET traces still cannot establish manual redirect policy. Retain zero qualifying captures under draft-2. |
| Status and transport outcome of that attempt | `probe.get_status` and diagnostic notes, with retries folded into final records | Preserve original numeric status counts separately. Do not convert UNREACHABLE, policy refusal or collector failure into a canonical transport error without matching attempt evidence. |
| Resource declared to expect payment | Previously listed URL and the author's time-specific verdict | A listing or OK verdict does not supply the corresponding draft-2 acquisition declaration. Set an unknown expectation when unrecorded. |
| Canonical header and body observations, each with actual bytes or explicitly observed absence | No raw header/base64 or raw response body fields in any of the 1,521 rows | Set strict terms provenance to unobserved for this replay. A v1 body classifier does not yield the v2 core fields or establish absence of bytes. |
| Agreement and resource binding | No retained raw pair from which to compare the complete projections or the advertised URL | Unavailable. Zero comparable pairs yield no measured conflict rate. |
| Independent evidence of a paid call | Source collector used unpaid requests | No paid-call, settlement or delivery metric. |

The offline mapper passes the preserved population and zero qualifying captures to the exact published Council observer. For each of its two checks, **0/1,521** have a measured result. The code treats missing records as unknown. The author’s published 1,350 answered, 171 unreachable and 950 OK remain available in the independently generated source-native section of the same output. [Source collector](https://github.com/meloliva14/x402-measure/blob/5ed60e00c3da3e5801532032c6c902a15eb684b9/preflight.py) · [Source accounting for retries](https://github.com/meloliva14/x402-measure/blob/5ed60e00c3da3e5801532032c6c902a15eb684b9/snapshot.py) · [Draft-2 observer](https://github.com/CSOAI-ORG/x402/blob/b76540bb5ff7b60c2504bab6ab63e0d7142f1a55/specs/extensions/measurement-profile/draft-2/observe-http.mjs)

## Supplemental evidence contract and controls

`import.schema.json` is a JSON Schema 2020-12 contract for any separately supplied capture supplement, not a representation of the November archive. It requires a declared single unpaid GET policy; the caller must retain evidence of acquisition and permission for any real bytes. Each location carries an observation flag and either a raw string or null. Observed true with null means observed absence. Observed false with null means unknown. The observer enforces one capture per in-population URL. Preserve a missing population member in the denominator. A real row supplement must record its immutable source, observed time, integrity digest and relation to the signed population separately before it can be represented as historical evidence. Existing native notes and the aggregate 462/950 cannot furnish such a supplement.

The enclosed synthetic data use three reserved .invalid URLs. One has a valid header and an observed empty body, one has an HTTP 404, and one lacks a capture. They yield availability 2 checked, 0 failed, 1 unmeasured and challenge correctness 2 checked, 1 failed, 1 unmeasured. A native-verdict-only input is rejected. JSON Schema validation accepted the sample and rejected five perturbations covering unobserved bytes, retry, a verdict-only row, a transport failure without a reason and the wrong request verb.

## Reproduce from public author files

The recorded environment used Node.js 24.22.3. The following commands download only the declared source files from the two public GitHub repositories. The runner receives local paths and performs no requests. Do not open or request URLs inside the census.

```sh
mkdir -p source
author='https://raw.githubusercontent.com/meloliva14/x402-measure/5ed60e00c3da3e5801532032c6c902a15eb684b9'
for f in observation.json signature.json; do
  curl -fsSL "$author/snapshots/2026-11-16/$f" -o "source/$f"
done
for f in index-pubkey.json targets.json preflight.py snapshot.py; do
  curl -fsSL "$author/$f" -o "source/$f"
done
observer='https://raw.githubusercontent.com/CSOAI-ORG/x402/b76540bb5ff7b60c2504bab6ab63e0d7142f1a55/specs/extensions/measurement-profile/draft-2/observe-http.mjs'
curl -fsSL "$observer" -o source/observe-http.mjs
node map-census.mjs source source/observe-http.mjs synthetic-example.json > rerun.json
cmp rerun.json census-receipt.json
```

Recorded receipt SHA-256: `520e490ac785465ab85bb3211f96e93ead4ce356aad0c39ebaaa31f31b4cd050`. Recorded under Node.js 24.22.3. No listed host was probed and no payment was made. The author’s signature authenticates the source file relative to their published repository key. Council’s derived receipt is identified by its digest. This research replay is an implemented local calculation over a historical file.
