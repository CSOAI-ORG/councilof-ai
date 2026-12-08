// SPDX-License-Identifier: MIT
// Research-only bidirectional lookup for exact already-verified index artifacts.
// SHA-256 is never inverted; the forward map is an untrusted retrieval aid.
// The caller MUST independently validate signed checkpoints, chain, issuer,
// source policy, freshness and authority before treating any traversal as evidence.
import {createHash} from 'node:crypto';
import {TextDecoder} from 'node:util';
const HASH=/^[a-f0-9]{64}$/;
const decoder=new TextDecoder('utf-8',{fatal:true});
export const rawSha256=bytes=>createHash('sha256').update(bytes).digest('hex');
export function buildDirectionalIndex(records){
 if(!Array.isArray(records)||records.length<1||records.length>2048)throw Error('RECORD_COUNT_UNQUALIFIED');
 const byHash=new Map(),childrenByParent=new Map();
 for(const bytes of records){
   if(!Buffer.isBuffer(bytes)||bytes.length>1048576||bytes.length<10)throw Error('RECORD_BYTES_UNQUALIFIED');
   const digest=rawSha256(bytes);
   if(byHash.has(digest))throw Error('DUPLICATE_RECORD');
   let record;
   try{record=JSON.parse(decoder.decode(bytes))}catch{throw Error('INVALID_JSON_OR_UTF8')}
   if(record?.schema!=='csoai.measurement-capsule-index/0.3'||
      !Number.isSafeInteger(record.chain_seq)||record.chain_seq<0||
      typeof record.date!=='string'||!/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(record.date)||
      !HASH.test(record.prev_index_sha256??''))throw Error('INVALID_INDEX_FIELDS');
   const node={digest,seq:record.chain_seq,date:record.date,parent:record.prev_index_sha256};
   byHash.set(digest,node);
   const children=childrenByParent.get(node.parent)||[];
   children.push(node);childrenByParent.set(node.parent,children);
 }
 const walk=(start,direction)=>{
   let node=byHash.get(start);if(!node)return {state:'UNKNOWN_START',hashes:[]};
   const seen=new Set(),hashes=[];
   for(let i=0;i<=byHash.size;i++){
     if(seen.has(node.digest))return {state:'CYCLE_HOLD',hashes};
     seen.add(node.digest);hashes.push(node.digest);
     if(direction==='backward'){
       const parent=byHash.get(node.parent);
       if(!parent)return {state:'TRUNCATED_UNVERIFIED_EARLIER_HISTORY',hashes,missing_parent:node.parent};
       if(parent.seq+1!==node.seq||parent.date>node.date)return {state:'SEQUENCE_OR_TIME_HOLD',hashes};
       node=parent;
     }else{
       const children=childrenByParent.get(node.digest)||[];
       if(children.length>1)return {state:'FORK_HOLD',hashes,competing_children:children.map(x=>x.digest)};
       if(!children.length)return {state:'NO_KNOWN_SUCCESSOR',hashes};
       const successor=children[0];
       if(successor.seq!==node.seq+1||successor.date<node.date)return {state:'SEQUENCE_OR_TIME_HOLD',hashes};
       node=successor;
     }
   }
   return {state:'BOUNDS_HOLD',hashes};
 };
 return {count:byHash.size,backward:digest=>walk(digest,'backward'),forward:digest=>walk(digest,'forward')};
}
