// Separate exact integer arithmetic and source-binding reader. Offline only.
import fs from 'node:fs';import crypto from 'node:crypto';import assert from 'node:assert/strict';
const H=b=>crypto.createHash('sha256').update(b).digest('hex');
const raw=fs.readFileSync('wrapped.json'),pin='39283889353388c211c347250c41c664b3bb72e54fb366be231a3df59949fe4f';assert.equal(H(raw),pin);
const doc=JSON.parse(raw),rows=fs.readFileSync('statements.jsonl','utf8').trim().split('\n').map(JSON.parse);
const names=['record','read','chain','contract','block','block_hash','atomic','scale','amount','symbol','raw_sha256','source_sha256','source_as_of','state'];
function normalize(n,d){assert(/^(0|[1-9][0-9]*)$/.test(n));assert(Number.isInteger(d)&&d>=0&&d<=255);if(d===0)return n;let s=n.padStart(d+1,'0');return s.slice(0,-d)+'.'+s.slice(-d)}
function parse(s){const a=s.split(' ');assert.equal(a.length,17);assert.equal(a[0],'HISTORICAL_READ');assert.deepEqual(a.slice(-2),['CURRENT_VALIDITY_UNKNOWN','AUTHORITY_NONE']);const x=Object.fromEntries(names.map((k,i)=>[k,a[i+1]]));assert(/^(0|[1-9][0-9]*)$/.test(x.scale));assert.equal(normalize(x.atomic,Number(x.scale)),x.amount);return x}
let count=0,changed=0,unsafe=0,ratios=0,missing=0;
for(const r of doc.records){
 for(const k of ['wrapped_total_supply','escrow_balance']){
  const v=r.reads?.[k];if(!v){missing++;continue}
  const side=k==='wrapped_total_supply'?r.wrapped:r.canonical;const row=rows[count++];const x=row.fields;
  const expected={record:r.id,read:k,chain:side.chain,contract:side.address,block:String(side.block.number),block_hash:side.block.hash,atomic:BigInt(v.raw).toString(),scale:String(v.decimals),amount:normalize(BigInt(v.raw).toString(),v.decimals),symbol:side.symbol,raw_sha256:H(v.raw),source_sha256:pin,source_as_of:doc.as_of,state:r.state};
  assert.deepEqual(x,expected);assert.deepEqual(parse(row.statement),expected);assert.equal(H(row.statement),row.statement_sha256);assert.equal(expected.atomic,v.atomic);assert.equal(expected.amount,v.normalized);assert.equal(expected.raw_sha256,v.raw_sha256);
  let n=BigInt(x.atomic),delta=BigInt(Number(n))-n;assert.equal(delta.toString(),row.binary64_integer_delta);if(delta!==0n)changed++;if(n>BigInt(Number.MAX_SAFE_INTEGER))unsafe++;
 }
 if(r.escrow_over_wrapped!==null&&r.escrow_over_wrapped!==undefined){let n=BigInt(r.reads.escrow_balance.atomic),d=BigInt(r.reads.wrapped_total_supply.atomic),q=n*1000000n/d;assert.equal((q/1000000n).toString()+'.'+(q%1000000n).toString().padStart(6,'0'),r.escrow_over_wrapped);ratios++}
}
assert.equal(count,rows.length);const p=JSON.parse(fs.readFileSync('precision-result.json'));assert.equal(changed,p.binary64_changed_values);assert.equal(unsafe,p.unsafe_range_values);assert.equal(ratios,p.exact_ratio_recomputations);assert.equal(missing,p.missing_read_count);
const result={records:doc.records.length,exact_numeric_and_language_checks:count,missing,changed,unsafe,ratios,source_pin:pin,scope:'Cross-language implementation agreement, same operator, retained public records only.'};fs.writeFileSync('node-result.json',JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
