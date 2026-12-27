/** Experimental authority reader: read-only signed Raft observations. Delivery needs separate deduplication.
 * Trusted resolver must authenticate the capsule/settlement binding outside this module.
 * The transport supplies the exact signed UTF-8 JSON bytes (never reserialise nanoseconds in JS).
 */
import type { AuthorityBinding, CurrentAuthority, TrustedAuthorityReader } from './_x402_authority_gate';
export type OrderBinding = AuthorityBinding & { order: string; packet: string; epoch: number; expiresAtMs: number };
export type Voter = { node: string; key: string };
export type SignedObservation = { messageB64: string; key: string; signature: string };
export type VoterRequest = ['status', string, string, string, number];
export type QueryVoter = (voter: Readonly<Voter>, request: VoterRequest, challenge: string, signal: AbortSignal) => Promise<SignedObservation>;
const hex = (s: string, n: number) => typeof s === 'string' && s.length === n*2 && /^[0-9a-f]+$/.test(s);
const bytes = (s: string) => Uint8Array.from(s.match(/../g)!, x => parseInt(x,16));
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
const age = 2000;
export function createQuorumReader(voters: readonly Voter[], resolve: (expected: Readonly<AuthorityBinding>, signal: AbortSignal) => Promise<OrderBinding|null>, query: QueryVoter): TrustedAuthorityReader {
  if(voters.length!==3 || new Set(voters.map(v=>v.key)).size!==3 || new Set(voters.map(v=>v.node)).size!==3 || voters.some(v=>!hex(v.key,32)||!v.node)) throw Error('invalid quorum pins');
  const pins=voters.map(v=>Object.freeze({...v}));
  return async (expected, signal) => {
    try {
      const binding=await resolve(expected,signal);
      if(!binding || signal.aborted || binding.transaction!==expected.transaction || binding.resource!==expected.resource || binding.responseSha256!==expected.responseSha256 || !hex(binding.packet,32) || !hex(binding.responseSha256,32) || typeof binding.order!=='string' || !binding.order || !Number.isSafeInteger(binding.epoch) || binding.epoch<1 || !Number.isSafeInteger(binding.expiresAtMs) || binding.expiresAtMs<=Date.now()) return null;
      const req: VoterRequest=['status',binding.order,'','',binding.epoch];
      async function checked(voter: Voter, request: VoterRequest) {
        try {
          const challenge=Array.from(crypto.getRandomValues(new Uint8Array(24)),x=>x.toString(16).padStart(2,'0')).join('');
          const proof=await query(voter,[...request],challenge,signal);
          if(signal.aborted || proof.key!==voter.key || !hex(proof.signature,64) || typeof proof.messageB64!=='string' || proof.messageB64.length>32000) return null;
          const raw=Uint8Array.from(atob(proof.messageB64),c=>c.charCodeAt(0));
          const key=await crypto.subtle.importKey('raw',bytes(voter.key),{name:'Ed25519'},false,['verify']);
          if(!await crypto.subtle.verify('Ed25519',key,bytes(proof.signature),raw))return null;
          const m=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
          // Nanoseconds are carried as original signed bytes; rounding here is only for freshness.
          if(m.node!==voter.node || m.challenge!==challenge || !same(m.request,request) || typeof m.at!=='number' || !Number.isFinite(m.at))return null;
          const observed=Math.floor(m.at/1e6),now=Date.now();
          if(observed>now || now-observed>age)return null;
          return {observed,result:m.result};
        }catch{return null;}
      }
      const replies=await Promise.all(pins.map(async voter=>{
        const reply=await checked(voter,req);
        if(!reply)return null;
        const state=reply.result;
        if(!Array.isArray(state)||state.length!==3||state[0]!==binding.epoch||state[1]!==true||!state[2]||typeof state[2]!=='object'||!Object.hasOwn(state[2],binding.order)||Object.keys(state[2]).length!==1||!same(state[2][binding.order],[binding.packet,binding.epoch,'CLAIMED',binding.transaction]))return null;
        return reply.observed;
      }));
      const times=replies.filter((x):x is number=>x!==null);
      const now=Date.now();
      if(signal.aborted || times.length<2 || now-Math.min(...times)>age || binding.expiresAtMs<=now)return null;
      return {...expected,scope:'RELEASE_PAID_ARTIFACT_V1',decision:'ALLOW',observedAtMs:Math.min(...times),expiresAtMs:Math.min(binding.expiresAtMs,Math.min(...times)+age),revision:`${binding.epoch}:${binding.packet}`} satisfies CurrentAuthority;
    }catch{return null;}
  };
}
