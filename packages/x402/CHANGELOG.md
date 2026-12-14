# Changes

## 0.2.1

- Package the merged buyer-response corrections: empty, pending, malformed or conflicting completion claims remain DELIVERY_UNKNOWN, with the original authorization retained for reconciliation.
- An explicitly failed or pending settlement cannot be labelled successful delivery. A positive HTTP acknowledgement remains transport evidence only.
- Keep receipt signature presence separate from cryptographic verification, delivered artifact bytes and recipient acceptance. No automatic paid retry is introduced.
- Preserve the existing offline measurement/comparison APIs and retained examples. This release changes no wallet, payment policy, cap or live endpoint.

## 0.2.0

- Add the offline `measurement-profile` entry and `csoai-x402-observe` command for declared unpaid HTTP populations.
- Preserve header/body provenance, capture unavailability, conflicts and separate reachability/challenge denominators.
- Include a replay of the six retained 5 December captures through the versioned method. Existing 0.1 observation/comparison APIs and archived output remain unchanged.

The method implements a proposed draft, not an adopted x402 standard or a payment/settlement test.
