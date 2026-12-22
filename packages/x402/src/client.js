/**
 * client.js — X402Client: the measurement-consumer buyer.
 * Loop B from BASE-METAMASK-GSPC-SEAMLESS-ARCHITECTURE.md:
 *   GSPC Route decides → 402 challenge → POLICY (fail-closed) → offer JWS verified
 *   → EIP-3009 signature → one paid request → receipt observation → decision record.
 * The key is a keystone session key — never a human's primary key.
 */
import fs from 'node:fs';
import crypto from 'node:crypto';
import { ethers } from 'ethers';
import { evaluate } from './policy.js';
import { verifyOfferJws } from './offer-jws.js';
import { classifyPaidResponse } from './receipt-observation.mjs';

const USDC = '0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913';
const X402_RESOURCE_FIELDS = ['url', 'description'];

export class X402Client {
  /**
   * @param {object} opts
   * @param {string} opts.privateKey  keystone session key (0x…, secp256k1)
   * @param {object} opts.policy      loaded policy (see policy.js)
   * @param {object} [opts.route]     {async decide({url, subject}) => {decision:'BUY'|'SKIP', basis}}
   * @param {string} [opts.didUrl]    DID doc URL override (tests)
   * @param {string} [opts.ledgerPath] decision-record ledger (defaults to policy.ledger)
   * @param {object} [opts.fetchImpl] fetch override (tests)
   */
  constructor({ privateKey, policy, route, didUrl, ledgerPath, fetchImpl }) {
    this.wallet = new ethers.Wallet(privateKey);
    this.policy = policy;
    this.route = route || null;
    this.didUrl = didUrl;
    this.ledgerPath = ledgerPath || policy.ledger || './decision-records.jsonl';
    this.fetchImpl = fetchImpl || ((u, o) => fetch(u, o));
  }

  #refuse(rec, reason) {
    rec.decision = 'REFUSED'; rec.reason = reason;
    this.#append(rec);
    return rec;
  }

  #append(rec) {
    try { fs.appendFileSync(this.ledgerPath, JSON.stringify(rec) + '\n'); } catch { /* best effort */ }
  }

  /** Buy one measurement/receipt. Discover the challenge with GET and select the paid method up front. */
  async buy({ url, subject, method = 'GET' }) {
    const rec = { ts: new Date().toISOString(), payer: this.wallet.address, url, subject };
    if (method !== 'GET' && method !== 'POST') return this.#refuse(rec, 'paid method must be GET or POST');

    // 1 · GSPC Route decides first (measurement drives spending)
    if (this.route) {
      try {
        const r = await this.route.decide({ url, subject });
        rec.route_basis = r.basis || null;
        if (r.decision !== 'BUY') return this.#refuse(rec, `route: ${r.reason || r.basis || 'SKIP'}`);
      } catch (e) {
        return this.#refuse(rec, `route error: ${e.message}`);
      }
    } else {
      rec.route_basis = 'policy-only (no route adapter)';
    }

    // 2 · challenge
    let ch;
    try {
      const r0 = await this.fetchImpl(url);
      const body = await r0.json().catch(() => null);
      if (r0.status === 200) return this.#refuse(rec, 'unexpected 200 — resource free or already settled');
      ch = body;
    } catch (e) {
      return this.#refuse(rec, `challenge fetch failed: ${e.message}`);
    }
    const acc = ch?.accepts?.[0];

    // 3 · policy — local re-check of every server term (fail-closed)
    const reasons = evaluate(this.policy, { url, subject, accepts: ch?.accepts, ledgerPath: this.ledgerPath });
    if (reasons.length) return this.#refuse(rec, reasons.join('; '));

    // 4 · offer-receipt JWS — verify BEFORE signing (we are the strictest buyer on the wire)
    const jws = ch?.extensions?.['offer-receipt']?.info?.offers?.[0]?.signature;
    if (this.policy.requireOfferJws) {
      const v = await verifyOfferJws(jws, { didUrl: this.didUrl, fetchImpl: this.fetchImpl });
      rec.offer_verified = v.ok;
      if (!v.ok) return this.#refuse(rec, `offer JWS: ${v.reason}`);
      rec.offer_kid = v.kid;
    } else {
      rec.offer_verified = false;
    }

    // 5 · EIP-3009 sign and submit once
    const nonce = '0x' + crypto.randomBytes(32).toString('hex');
    const now = Math.floor(Date.now() / 1000);
    const domain = { name: 'USD Coin', version: '2', chainId: 8453, verifyingContract: USDC };
    const types = { TransferWithAuthorization: [
      { name: 'from', type: 'address' }, { name: 'to', type: 'address' }, { name: 'value', type: 'uint256' },
      { name: 'validAfter', type: 'uint256' }, { name: 'validBefore', type: 'uint256' }, { name: 'nonce', type: 'bytes32' }] };
    const message = { from: this.wallet.address, to: acc.payTo, value: String(acc.amount),
      validAfter: String(now - 60), validBefore: String(now + 300), nonce };
    const signature = await this.wallet.signTypedData(domain, types, message);
    const xPayment = Buffer.from(JSON.stringify({
      x402Version: 2, scheme: 'exact', network: 'eip155:8453',
      payload: { signature, authorization: message }, resource: url,
    })).toString('base64');

    const headers = { 'x-payment': xPayment };
    if (method === 'POST') headers['Content-Type'] = 'application/json';
    let response;
    try {
      response = await this.fetchImpl(url, { method, headers, redirect: 'manual' });
    } catch {
      // The remote side may have processed the attempt before the response was lost.
    }

    // 6 · retain the observation and the nonce for reconciliation, without storing the signed request.
    rec.method = method;
    rec.authorization_nonce = nonce;
    rec.amount_atomic = String(acc.amount);
    rec.payTo = acc.payTo;
    rec.http_status = response?.status ?? null;
    if (rec.http_status === 200) {
      // Transport and service acknowledgement are distinct from cryptographic
      // settlement, an authenticated receipt and a buyer-accepted deliverable.
      // A malformed or error 200 is still DELIVERY_UNKNOWN and must reserve cap
      // exposure under the original nonce (no blind paid retry).
      const body = await response.json().catch(() => null);
      const observation = classifyPaidResponse(body);
      rec.decision = observation.state === 'HTTP_200_DELIVERY_RESPONSE_OBSERVED'
        ? 'BOUGHT' : 'DELIVERY_UNKNOWN'; // legacy successful-response label, NOT settled funds
      rec.receipt_state = observation.receipt_state;
      rec.receipt_signature_present = observation.receipt_signature_present;
      rec.receipt_signed = observation.receipt_signature_cryptographically_verified;
      rec.settlement_cryptographically_verified = false;
      rec.delivered_artifact_bytes_verified = false;
      rec.recipient_acceptance_verified = false;
      if (observation.reason) rec.reason = observation.reason;
      // Never store attacker-supplied alleged signatures in this private
      // ledger; exact signature/recipient validation belongs to a verifier.
    } else {
      // The remote request may have executed despite any 30x/40x/50x response.
      // Do not follow the redirect or interpret the error body as success.
      // Cancel unconsumed body streams to release pooled HTTP connections.
      try { await response?.body?.cancel?.(); } catch { /* cancellation is best effort */ }
      rec.decision = 'DELIVERY_UNKNOWN';
      rec.reason = 'paid request outcome unconfirmed; reconcile the original authorization';
      rec.receipt_state = null;
      rec.receipt_signature_present = false;
      rec.receipt_signed = false;
      rec.settlement_cryptographically_verified = false;
      rec.delivered_artifact_bytes_verified = false;
      rec.recipient_acceptance_verified = false;
    }
    this.#append(rec);
    return rec;
  }
}
