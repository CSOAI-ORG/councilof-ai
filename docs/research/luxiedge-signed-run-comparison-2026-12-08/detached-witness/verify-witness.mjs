// Research-only offline verifier. Trust policy must be obtained independently.
import {createHash,createPublicKey,verify} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const H=b=>createHash('sha256').update(b).digest('hex');
const bytes=x=>Buffer.from(JSON.stringify(x)+'\n','utf8');
export function check(mb,pb,src,trust){
 if(H(src)!==trust.source_sha256)throw Error('source pin');
 const m=JSON.parse(mb),p=JSON.parse(pb),s=JSON.parse(src),c=m.claim;
 if(m.profile!==trust.profile||c.profile!==trust.profile||JSON.stringify(m.required_algs)!==JSON.stringify(trust.required_algs)||JSON.stringify(c.required_algs)!==JSON.stringify(trust.required_algs))throw Error('policy downgrade');
 if(H(bytes(c))!==m.claim_sha256||H(pb)!==m.detached_sha256)throw Error('object pin');
 if(c.source_sha256!==trust.source_sha256||c.checkpoint_sha256!==trust.checkpoint_sha256||s.checkpoint_sha256!==trust.checkpoint_sha256||c.epoch!==trust.epoch||c.size!==trust.size)throw Error('checkpoint scope');
 if(JSON.stringify(c.roots)!==JSON.stringify({combined:s.checkpoint.combined_root,observation:s.checkpoint.lanes.observation,appraisal:s.checkpoint.lanes.appraisal,admission:s.checkpoint.lanes.admission}))throw Error('roots mismatch');
 if(c.authority!=='NONE'||c.status!=='FIRST_PARTY_RESEARCH'||c.execution_occurrences!=='NOT_ESTABLISHED')throw Error('claim escalation');
 if(JSON.stringify(c.key_pins)!==JSON.stringify(trust.keys)||Object.keys(p).sort().join()!==trust.required_algs.slice().sort().join())throw Error('missing/unexpected signer');
 for(const a of trust.required_algs){
  const w=p[a];if(w.algorithm!==a)throw Error('algorithm mismatch');
  const keyBytes=Buffer.from(w.public_key_der_base64,'base64');
  if(H(keyBytes)!==trust.keys[a])throw Error('untrusted key');
  const key=createPublicKey({key:keyBytes,format:'der',type:'spki'});
  if(key.asymmetricKeyType!==a||!verify(null,bytes(c),key,Buffer.from(w.signature_base64,'base64')))throw Error('signature invalid');
 }
 return true;
}

if(process.argv[1]&&pathToFileURL(resolve(process.argv[1])).href===import.meta.url){
 const [source,manifest,proof,policy,pin]=process.argv.slice(2);
 if(!source||!manifest||!proof||!policy||!/^([a-f0-9]{64})$/.test(pin||''))throw Error('Supply source, manifest, detached proof, policy and independently acquired policy SHA-256');
 const p=readFileSync(policy);
 if(H(p)!==pin)throw Error('trust policy pin mismatch');
 const trust=JSON.parse(p);
 if(JSON.stringify(trust.required_algs)!==JSON.stringify(['ed25519','ml-dsa-65']))throw Error('unsupported policy');
 if(!check(readFileSync(manifest),readFileSync(proof),readFileSync(source),trust))throw Error('invalid');
 console.log(JSON.stringify({verified:true,scope:'pinned first-party research witness only',authority:'NONE',execution_occurrences:'NOT_ESTABLISHED',independent_custody:false}));
}
