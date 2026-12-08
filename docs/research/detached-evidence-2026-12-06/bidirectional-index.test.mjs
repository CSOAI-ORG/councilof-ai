// SPDX-License-Identifier: MIT
import test from 'node:test';
import assert from 'node:assert/strict';
import {rawSha256,buildDirectionalIndex} from './bidirectional-index.mjs';
const make=(seq,day,prev,tag='')=>Buffer.from(JSON.stringify({
 schema:'csoai.measurement-capsule-index/0.3',chain_seq:seq,date:day,
 prev_index_sha256:prev,what_this_is:tag}));
const old=make(40,'2026-12-04','a'.repeat(64)),oldHash=rawSha256(old);
const next=make(41,'2026-12-05',oldHash),nextHash=rawSha256(next);
test('reverse lookup finds exact predecessor and refuses to claim a genesis',()=>{
 const r=buildDirectionalIndex([old,next]).backward(nextHash);
 assert.equal(r.state,'TRUNCATED_UNVERIFIED_EARLIER_HISTORY');
 assert.deepEqual(r.hashes,[nextHash,oldHash]);
 assert.equal(r.missing_parent,'a'.repeat(64));
});
test('forward lookup uses materialized adjacency, not inverted SHA',()=>{
 const r=buildDirectionalIndex([old,next]).forward(oldHash);
 assert.equal(r.state,'NO_KNOWN_SUCCESSOR');
 assert.deepEqual(r.hashes,[oldHash,nextHash]);
});
test('changed predecessor bytes sever exact digest linkage',()=>{
 const tampered=make(40,'2026-12-04','a'.repeat(64),'tampered');
 const r=buildDirectionalIndex([tampered,next]).backward(nextHash);
 assert.equal(r.hashes.length,1);assert.equal(r.missing_parent,oldHash);
});
test('two children of same parent are FORK_HOLD, not implicit consensus',()=>{
 const forged=make(41,'2026-12-05',oldHash,'unsigned competing child');
 const r=buildDirectionalIndex([old,next,forged]).forward(oldHash);
 assert.equal(r.state,'FORK_HOLD');assert.equal(r.competing_children.length,2);
});
test('duplicate record does not become duplicate vote',()=>{
 assert.throws(()=>buildDirectionalIndex([old,next,next]),/DUPLICATE_RECORD/);
});
test('skip of chain sequence fails closed in both traversal directions',()=>{
 const skip=make(43,'2026-12-05',oldHash);const g=buildDirectionalIndex([old,skip]);
 assert.equal(g.forward(oldHash).state,'SEQUENCE_OR_TIME_HOLD');
 assert.equal(g.backward(rawSha256(skip)).state,'SEQUENCE_OR_TIME_HOLD');
});
test('malformed or oversized records fail before traversal',()=>{
 assert.throws(()=>buildDirectionalIndex([Buffer.from('invalid')]),/RECORD_BYTES_UNQUALIFIED/);
 assert.throws(()=>buildDirectionalIndex([Buffer.from(''.padEnd(1048577,'x'))]),/RECORD_BYTES_UNQUALIFIED/);
 assert.throws(()=>buildDirectionalIndex([Buffer.from('{not json}')]),/INVALID_JSON_OR_UTF8/);
});
test('historical index shape with malformed predecessor cannot be silently accepted',()=>{
 assert.throws(()=>buildDirectionalIndex([make(40,'2026-12-04','oops')]),/INVALID_INDEX_FIELDS/);
});
