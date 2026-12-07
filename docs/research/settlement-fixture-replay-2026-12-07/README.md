# Two-party agent settlement evidence replay

Council research, 7 December 2026. An auditor can replay the same saved inputs in Python and Node, inspect each issuer's statement and read a correction back from a local receiver. The experiment exercises the A–O matrix in [design #5351](https://github.com/CSOAI-ORG/councilof-ai/pull/5351). Implementation and independent acceptance are tracked in [#5352](https://github.com/CSOAI-ORG/councilof-ai/issues/5352).

## Reproduce the saved result

Use Python 3.9 or later with `cryptography`, and Node 22 or later. From this directory:

```sh
python3 prepare.py /tmp/council-settlement-source
python3 run.py /tmp/council-settlement-source --output /tmp/council-settlement-result.json
cmp result.json /tmp/council-settlement-result.json
```

The preparation step retrieves six files from immutable public Git commits. `sources.json` pins every byte. An auditor can supply the six files offline. The replay reads these local sources, verifies their hashes, and uses one ephemeral IPv4 loopback listener with a temporary SQLite database. It has no wallet, production signer, chain client, third-party probe, department action, or persistent receiver.

## Observations

| Cases | Input and observed result |
| --- | --- |
| A–D | Seven HTTP examples cover A–F. Header-only and body-only terms stayed distinct. Matching and conflicting terms remained visible. The pinned draft's canonical-header check passed in D while the agreement field reported a conflict. Both fields belong in a decision. |
| E–F | A timeout produced availability failure and an unmeasured challenge. HTTP 404 and 500 each produced a reachable response and a failed challenge check. |
| G–K | Separate test keys signed issuer-labelled statements. A payer submission did not generate a settlement or delivery. Facilitator settlement without a seller statement left delivery unknown. Seller delivery had no buyer acceptance. A buyer digest mismatch remained a conflict. Payer and seller records with the same transaction retained separate identities. |
| L | Six statements crossed a local HTTP connection. The receiver acknowledged each, stored exact signed payload bytes in SQLite and returned their digests. The seller correction `c1` points back to `d1`. The buyer's earlier receipt still describes the original digest. Retrying the six envelopes added zero rows. |
| M–N | The fixture clock reached a mandate expiry boundary, observed revocation, and detected changed subject bytes. Payer-submission and seller-delivery duplicate keys were counted on separate paths; the lab has no effect interface. |
| O | The existing MCD1 receiver authenticated a signed historical index, verified capsule membership, exposed a missing detached object, held an aged fixture-time checkpoint and rejected a wrong index before calling the resolver. |
| Additional controls | The suite includes a matching positive buyer acceptance, wrong issuer, changed bytes, invalid signature, missing predecessor, foreign transaction and three kinds of mandate drift. |

The two language implementations agreed on 7 HTTP rows and 21 statement sequences. Both used Council-controlled code and the same fixed test inputs. Case O ran in the pinned Node MCD1 receiver; case L used a separate Python loopback receiver. The result stores the exact retained event IDs, issuers, predecessor references, observed states and digest readbacks.

## What the replay measures

All statement bytes, signatures and public keys in this directory are synthetic. The G input is a signed lab statement asserting submission. The real wallet payload, on-chain settlement, seller business idempotency and delivery to an outside buyer remain unmeasured. The HTTP inputs are captured-field fixtures, not wire captures. Source and collector clocks, OCI environment attestation, production checkpoint freshness, v1 SDK coverage and deployment are outside this experiment. The digest check on an independently keyed buyer fixture exercises the logic only. It supplies no external organisational acceptance.

The archived MCD1 index authenticates a historical measurement capsule. The synthetic settlement events have never been inserted into that signed index. A production receiver integration must preserve these identities and their separate provenance. No settlement schema, x402 upstream profile, signing policy, formal GSPC measurement or MEOK execution rule changes in this work.

## Release decisions

1. A named maintainer and human reviewer settle the mapping and versions, including a real protocol-specific signed-payload fixture and separate v1 coverage.
2. Integrate the reviewed event mappings with the existing carrier. Exercise all three x402 execution orderings, concurrent idempotency and conflicting histories before enabling any effect-bearing route.
3. Obtain a signed or pinned receiver acknowledgement for the actual new records under a documented receiver policy. Preserve the six-record local experiment as the comparison.
4. Run the pinned archive on an authorized namespace-scoped OpenShift job and preserve its image digest, receipt and logs.
5. An unrelated operator runs the kit and returns its own acknowledgement. A named buyer then supplies its own acceptance predicate, cost baseline and buying decision.

See `result.json` for complete per-row output, `vectors.json` for inputs and expected states, and `lab-public-keys.json` for public test keys. The signed-record and MCD1 checks are deliberately separate experiments.

## Recheck an upstream payer signature

A supplemental offline check verifies the x402 Foundation's published EIP-3009 example using the repository's pinned ethers 6.17.0. The signature recovers its named payer, and the authorization amount and recipient match the example's terms. Its authorization expired on 27 February 2025. This tests the archived signature and leaves submission, balance, facilitator acceptance, settlement and delivery unmeasured. The Foundation supplied an example in its specification; Council ran this check.

From the replay directory, with the monorepo's `packages/x402` locked dependencies installed:

```sh
curl --fail --silent --show-error https://raw.githubusercontent.com/x402-foundation/x402/b76751b108605fe958fd99c6c0014dc8e608f02f/specs/schemes/exact/scheme_exact_evm.md -o /tmp/x402-exact-evm.md
node official-payload.mjs /tmp/x402-exact-evm.md ../../../packages/x402 > /tmp/council-signature-result.json
cmp official-payload-result.json /tmp/council-signature-result.json
```

The checker validates the entire source document's digest before parsing the example. [Upstream source](https://github.com/x402-foundation/x402/blob/b76751b108605fe958fd99c6c0014dc8e608f02f/specs/schemes/exact/scheme_exact_evm.md)
