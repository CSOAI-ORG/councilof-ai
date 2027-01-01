import {createHash,generateKeyPairSync,sign,verify,createPublicKey} from "node:crypto";
import {readFileSync,writeFileSync} from "node:fs";
import assert from "node:assert/strict";
const H=(...p)=>createHash("sha256").update(Buffer.concat(p)).digest();
const leaf=id=>H(Buffer.from([0]),Buffer.from(id,"hex"));
const branch=(a,b)=>H(Buffer.from([1]),a,b);
function largestBelow(n){let k=1;while(2*k<n)k*=2;return k;}
function root(ids){
 if(ids.length===0)return H();
 if(ids.length===1)return leaf(ids[0]);
 const k=largestBelow(ids.length);return branch(root(ids.slice(0,k)),root(ids.slice(k)));
}
function proof(ids,i){
 if(ids.length===1)return [];
 const k=largestBelow(ids.length);
 return i<k?[...proof(ids.slice(0,k),i),["R",root(ids.slice(k)).toString("hex")]]:[...proof(ids.slice(k),i-k),["L",root(ids.slice(0,k)).toString("hex")]];
}
function check(id,p,target){
 let a=leaf(id);for(const [dir,s] of p){const b=Buffer.from(s,"hex");if(dir==="L")a=branch(b,a);else if(dir==="R")a=branch(a,b);else return false;}
 return a.toString("hex")===target;
}
const source=JSON.parse(readFileSync("sealed-replay.json","utf8"));
const ids=source.events.map(x=>x.id);
assert.equal(new Set(ids).size,ids.length);
const heads=ids.map((id,i)=>({size:i+1,root:root(ids.slice(0,i+1)).toString("hex"),predecessor:i?root(ids.slice(0,i)).toString("hex"):null}));
const final=heads.at(-1).root;
const inclusion=ids.map((id,i)=>({id,index:i,path:proof(ids,i)}));
assert.equal(inclusion.filter(x=>check(x.id,x.path,final)).length,3);
assert.equal(check(ids[2],inclusion[0].path,final),false);
assert.notEqual(root([...ids].reverse()).toString("hex"),final);
assert.notEqual(root(ids.slice(0,2)).toString("hex"),final);
const manifest={schema:"csoai.demo/append-only-claim-root/1",encoding:"SHA256(0x00 || event-id bytes), SHA256(0x01 || left || right)",label:"Sandbox roots; no production ceremony or timestamp anchor",heads,inclusion};
if(process.argv.includes("--seal")){
 const {publicKey,privateKey}=generateKeyPairSync("ed25519");
 const sig=sign(null,Buffer.from(JSON.stringify(manifest)),privateKey).toString("hex");
 writeFileSync("root-manifest.json",JSON.stringify({manifest,signature:sig,publicKey:publicKey.export({format:"jwk"})},null,2)+"\n");
}
const observed=JSON.parse(readFileSync("root-manifest.json","utf8"));
assert.deepEqual(observed.manifest,manifest);
assert.equal(verify(null,Buffer.from(JSON.stringify(manifest)),createPublicKey({key:observed.publicKey,format:"jwk"}),Buffer.from(observed.signature,"hex")),true);
console.log(JSON.stringify({roots:heads.length,head:final,verifiedInclusions:3,wrongLeafRejected:true,skipRejected:true,reorderRejected:true,productionRoot:false}));
