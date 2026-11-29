import assert from "node:assert/strict";
import test from "node:test";

import { ROSTER, ratioString, SCHEMA, readPair, CHAINS } from "./wrapped-asset-parity-reader.mjs";

test("ratio is computed in BigInt with six places, truncated not rounded, no float", () => {
  // 52,222,558 / 48,501,527 = 1.0767197… → truncated to six places.
  assert.equal(ratioString(52_222_558_000000n, 48_501_527_000000n), "1.076719");
  assert.equal(ratioString(1n, 3n), "0.333333");
  assert.equal(ratioString(5n, 0n), null);
});

test("every roster entry names its backing model, and only escrow entries name an escrow", () => {
  for (const e of ROSTER) {
    assert.ok(["escrow", "native", "custodial"].includes(e.backing_model), e.id);
    if (e.backing_model === "escrow") assert.match(e.escrow, /^0x[0-9a-fA-F]{40}$/, e.id);
    else if (e.backing_model === "native") assert.ok(e.note && /natively|native/i.test(e.note), `${e.id} must say why no parity is claimed`);
    else assert.ok(e.note && /INDEXED, no parity claimed/.test(e.note) && e.escrow === null, `${e.id} custodial rows claim nothing`);
    assert.match(e.wrapped.address, /^0x[0-9a-fA-F]{40}$/);
    if (e.backing_model !== "custodial") assert.match(e.canonical.address, /^0x[0-9a-fA-F]{40}$/);
  }
  assert.equal(new Set(ROSTER.map((e) => e.id)).size, ROSTER.length, "ids are unique");
});

test("schema id is versioned", () => {
  assert.match(SCHEMA, /^csoai\.wrapped-asset-parity\/\d+\.\d+$/);
});


test("batch reader uses separate source contract decimal precision", async (t) => {
  const entry = ROSTER.find(e => e.id === "usdc.e:arbitrum");
  const pins = Object.fromEntries([entry.wrapped.chain, entry.canonical.chain].map(ch => [ch, {rpc: CHAINS[ch].rpc, hex: "0x100", number: 256, hash: "0x"+"ab".repeat(32), timestamp: 1780000000}]));
  t.mock.method(globalThis, "fetch", async (_url, init) => {
    const {params} = JSON.parse(init.body);
    const {to,data}=params[0];
    const n=data==="0x313ce567" ? (to.toLowerCase()===entry.canonical.address.toLowerCase()?18n:6n) : data==="0x18160ddd" ? 2000000n : 3000000000000000000n;
    return new Response(JSON.stringify({jsonrpc:"2.0",id:1,result:"0x"+n.toString(16).padStart(64,"0")}));
  });
  const row=await readPair(entry,pins);
  assert.equal(row.state,"ESCROW_PARITY_READ");
  assert.equal(row.escrow_over_wrapped,"1.500000");
  assert.equal(row.reads.escrow_balance.decimals,18);
});
