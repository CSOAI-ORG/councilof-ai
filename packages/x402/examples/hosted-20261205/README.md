# Replay the 5 December hosted observations

Council collected two unpaid GET responses from each of three Council endpoints inside a Red Hat OpenShift development Job on 5 December 2026. The first request began at 02:28:51.076 UTC and the final response completed at 02:29:02.715 UTC. All six returned HTTP 402 and readable version 2 challenges with matching core fields in their headers and bodies. The three pairs retained the same required terms across this interval.

From the package root, run the following with Node 22 or later.

```sh
node examples/hosted-20261205/replay.mjs
```

The command checks the included digests and compares its output byte for byte with the retained result. It performs the replay locally. It accepts the original public response bytes saved in `pairs.json.gz`, which includes each requested URL, capture time, status, challenge header and body. The file `capture-manifest.json` records acquisition times and separate response digests. The file `receipt.json` pins the product revision and container images.

Five labelled controls derive from this run’s signed-feed capture. A changed amount in both locations produces a changed-terms finding. A body-only change requires review. An absent capture and unresolved temporal order require review. The retained header can still be compared when the body is absent.

The recorded hosted run executed the JavaScript product twice, producing the same 4,996 output bytes. Its Python stage projected three unsigned Evidence Fabric events and passed them through an ephemeral loopback OTLP/HTTP receiver using upstream protobuf classes. The receiver returned HTTP 200 and preserved all three event IDs, states and subjects. This public JavaScript example reproduces the challenge comparison. The receiver counts in the receipt describe the original hosted run.

Council operated both the public routes and the measurement Job. The observation window covers two instants per route. Optional metadata, offer-signature verification, later service availability, settlement, delivery and external customer acceptance each require their own evidence.
