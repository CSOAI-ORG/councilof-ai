import { createHash, createPublicKey, verify } from 'node:crypto';
import { isDeepStrictEqual } from 'node:util';
const roles = new Map(Object.entries({submitted:'payer',settled:'facilitator',ack:'seller',sent:'seller',correction:'seller',received:'buyer',accepted:'buyer',mandate:'mandator',revocation:'mandator'}));
const predecessors = {correction:'sent',accepted:'received',revocation:'mandate'};
const hex = /^[0-9a-f]{64}$/;
function instant(value) {
  if (typeof value !== 'string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(value)) throw Error('malformed');
  const timestamp = Date.parse(value);
  if (!Number.isFinite(timestamp) || new Date(timestamp).toISOString().replace('.000Z','Z') !== value) throw Error('malformed');
  return timestamp;
}
function decode(value) {
  if (typeof value !== 'string') throw Error('malformed');
  const bytes = Buffer.from(value, 'base64');
  if (bytes.toString('base64') !== value) throw Error('malformed');
  return bytes;
}
function read(envelope, keys, binding, at) {
  const raw = decode(envelope.bytes_b64);
  if (createHash('sha256').update(raw).digest('hex') !== envelope.sha256) throw Error('digest-mismatch');
  const event = JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
  const {kind,issuer} = event;
  if (!roles.has(kind) || roles.get(kind) !== issuer) throw Error('issuer-mismatch');
  const key = createPublicKey({key: decode(keys[issuer]),format:'der',type:'spki'});
  if (!verify(null,raw,key,decode(envelope.signature_b64))) throw Error('signature-invalid');
  if (event.context !== 'council-settlement-lab-v1' || !isDeepStrictEqual(event.binding,binding)) throw Error('binding-mismatch');
  if (instant(event.observed_at)>at || typeof event.id !== 'string' || !event.id) throw Error('malformed');
  if (['sent','received','accepted','correction'].includes(kind) && !hex.test(event.digest)) throw Error('malformed');
  if (['submitted','sent'].includes(kind) && typeof event.idempotency !== 'string') throw Error('malformed');
  if (kind === 'mandate') {
    instant(event.expires);
    if (!hex.test(event.subject_digest)) throw Error('malformed');
  }
  return event;
}

export function evaluate(row, keys, binding, actionAt) {
  const at = instant(actionAt);
  const records = new Map(), byKind = new Map(), used = new Map();
  let duplicates = 0, correction = 'none', problem = null, sentDigest = null;
  try {
    for (const envelope of row.events) {
      const event = read(envelope,keys,binding,at);
      const {id,kind,issuer,...fields} = event;
      if (records.has(id)) {
        if (!isDeepStrictEqual(event,records.get(id))) throw Error('identity-conflict');
        duplicates++;
        continue;
      }
      if (kind === 'submitted' || kind === 'sent') {
        const key = JSON.stringify([issuer,kind,event.idempotency]);
        if (used.has(key)) {
          if (!isDeepStrictEqual(fields,used.get(key))) throw Error('identity-conflict');
          duplicates++;
          continue;
        }
        used.set(key,fields);
      }
      if (Object.hasOwn(predecessors,kind)) {
        const prior = records.get(event.predecessor);
        if (!prior || prior.kind !== predecessors[kind] || prior.issuer !== issuer) throw Error('relation-mismatch');
        if (kind === 'accepted' && (prior.digest !== event.digest || event.predicate !== 'fixture:review-v1')) throw Error('relation-mismatch');
      }
      if (kind === 'sent' || kind === 'correction') sentDigest = event.digest;
      if (kind === 'correction') correction = 'supersedes';
      if (kind === 'revocation') correction = 'revokes';
      records.set(id,event);
      byKind.set(kind,event);
    }
  } catch (error) {
    const reasons = ['digest-mismatch','issuer-mismatch','signature-invalid','binding-mismatch','identity-conflict','relation-mismatch'];
    problem = reasons.includes(error.message) ? error.message : 'malformed';
  }
  let authority = 'absent';
  const mandate = byKind.get('mandate');
  if (mandate) {
    if (byKind.get('revocation')?.predecessor === mandate.id) authority = 'revoked';
    else if (instant(mandate.expires) <= at) authority = 'expired';
    else if (mandate.subject_digest !== row.current_digest) authority = 'changed-subject';
    else authority = 'valid';
  }
  let delivery = sentDigest ? 'sent-claimed' : 'unknown';
  const received = byKind.get('received');
  if (received && sentDigest) {
    if (sentDigest !== received.digest) delivery = 'digest-mismatch';
    else delivery = byKind.get('accepted')?.predecessor === received.id ? 'buyer-accepted' : 'buyer-received';
  }
  const payment = byKind.has('settled') ? 'settled-observed' : byKind.has('submitted') ? 'submitted' : 'unmeasured';
  const complete = delivery === 'buyer-accepted' && ['submitted','settled','ack','sent','received','accepted'].every(k=>byKind.has(k));
  return {payment,delivery,integrity:problem ?? (delivery==='digest-mismatch'?'conflict':complete?'complete':'partial'),
    authority,correction,duplicates,retained:Array.from(records.values(),v=>[v.id,v.issuer,v.kind,v.predecessor??null])};
}
