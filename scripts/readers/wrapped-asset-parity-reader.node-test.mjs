import assert from "node:assert/strict";
import test from "node:test";

import { ROSTER, ratioString, SCHEMA, readPair, readAll, CHAINS } from "./wrapped-asset-parity-reader.mjs";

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

const rpcWord = n => "0x"+BigInt(n).toString(16).padStart(64,"0");
const blockHash = "0x"+"ab".repeat(32);
const block = {number:"0x100", hash:blockHash, timestamp:"0x6a000000"};
const result = (value,id=1) => new Response(JSON.stringify({jsonrpc:"2.0",id,result:value}));
const nativeEntry = ROSTER.find(e=>e.id==="usdc:base");
const basePins = () => ({base:{rpc:CHAINS.base.rpc,hex:block.number,number:256,hash:block.hash,timestamp:parseInt(block.timestamp,16)}});
test("mismatched JSON-RPC reply identity is not an admitted quantity", async t=>{
  t.mock.method(globalThis,"fetch",async()=>result(rpcWord(6),99));
  const row=await readPair(nativeEntry,basePins());
  assert.equal(row.state,"UNMEASURED");
  assert.equal(row.reads.wrapped_total_supply,undefined);
});
test("a short ABI quantity is not a uint256 response", async t=>{
  t.mock.method(globalThis,"fetch",async(_url,init)=>{
    const q=JSON.parse(init.body);
    return result(q.method==="eth_getBlockByNumber"?block:"0x06");
  });
  const row=await readPair(nativeEntry,basePins());
  assert.equal(row.state,"UNMEASURED");
});
test("a fallback returning a different block hash cannot supply a quantity", async t=>{
  let fallbackCalls=0;
  t.mock.method(globalThis,"fetch",async(url,init)=>{
    const q=JSON.parse(init.body);
    if(url===CHAINS.base.rpc)return new Response("",{status:503});
    if(q.method==="eth_getBlockByNumber")return result({...block,hash:"0x"+"cd".repeat(32)});
    fallbackCalls++;return result(rpcWord(6));
  });
  const row=await readPair(nativeEntry,basePins());
  assert.equal(row.state,"UNMEASURED");
  assert.equal(fallbackCalls,0);
});
test("second operator must confirm both requested height and hash",async t=>{
  t.mock.method(globalThis,"fetch",async(_url,init)=>{
    const q=JSON.parse(init.body);
    if(q.method==="eth_getBlockByNumber")return result(q.params[0]==="finalized"?block:{...block,number:"0x101"});
    return result(rpcWord(6));
  });
  const doc=await readAll([nativeEntry]);
  assert.equal(doc.records[0].state,"UNMEASURED");
});
test("matched fallback records the decimal bytes and their source operator", async t=>{
  t.mock.method(globalThis,"fetch",async(url,init)=>{
    const q=JSON.parse(init.body);
    if(url===CHAINS.base.rpc)return new Response("",{status:503});
    return result(q.method==="eth_getBlockByNumber"?block:rpcWord(q.params[0].data==="0x313ce567"?6:1000000));
  });
  const row=await readPair(nativeEntry,basePins());
  assert.equal(row.state,"UNCHECKABLE_NATIVE_ISSUANCE");
  assert.equal(row.reads.wrapped_total_supply.decimals_raw,rpcWord(6));
  assert.equal(row.reads.wrapped_total_supply.decimals_operator,row.reads.wrapped_total_supply.operator);
});
