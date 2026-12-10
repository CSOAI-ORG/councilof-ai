// SPDX-License-Identifier: Apache-2.0
/**
 * A successful HTTP transport response is not settlement or a verified receipt.
 * No cryptographic verification is performed here. This pure helper is designed
 * to preserve nonce/cap accounting as DELIVERY_UNKNOWN on ambiguous outcomes.
 */
const POSITIVE=new Set(["COMMISSIONED","DELIVERED","READY","SUCCESS","SUCCEEDED","SETTLED"]);
const isObj=x=>x&&typeof x==="object"&&!Array.isArray(x);
export function classifyPaidResponse(body) {
  const status=isObj(body)&&typeof body.status==="string"?body.status.trim().toUpperCase():"";
  const delivery=isObj(body)&&typeof body.delivery_state==="string"?body.delivery_state.trim().toUpperCase():"";
  // A positive delivery label never overrides an explicit contradictory
  // PENDING/FAILED status. Require every present outcome field to agree on
  // a recognised positive acknowledgement; conflicts remain unknown.
  const outcomeFields=[status,delivery].filter(Boolean);
  // A purported delivery must not be treated even as legacy transport success
  // when the same response explicitly contradicts settlement. Absent settlement
  // metadata is still only an unverified HTTP acknowledgement.
  const hasSettlement=isObj(body)&&Object.hasOwn(body,"settlement_state");
  const settlement=hasSettlement&&typeof body.settlement_state==="string"
    ? body.settlement_state.trim().toUpperCase() : "";
  const settlementContradicts=hasSettlement&&settlement!=="SETTLED";
  const claimed=!settlementContradicts&&outcomeFields.length>0&&outcomeFields.every(x=>POSITIVE.has(x));
  const evidence=claimed?(status||delivery):null;
  const signaturePresent=isObj(body)&&typeof body.sig_ed25519==="string"&&body.sig_ed25519.length>0;
  return {
    state:claimed?"HTTP_200_DELIVERY_RESPONSE_OBSERVED":"DELIVERY_UNKNOWN",
    reason:claimed?null:(settlementContradicts
      ? "HTTP 200 contains an inconsistent settlement claim; reconcile the original authorization"
      : "HTTP 200 without a recognised positive delivery response; reconcile the original authorization"),
    receipt_state:evidence,
    receipt_signature_present:Boolean(signaturePresent),
    receipt_signature_cryptographically_verified:false,
    settlement_cryptographically_verified:false,
    delivered_artifact_bytes_verified:false,
    recipient_acceptance_verified:false,
  };
}
