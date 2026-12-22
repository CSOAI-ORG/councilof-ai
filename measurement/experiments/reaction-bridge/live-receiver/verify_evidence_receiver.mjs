// SPDX-License-Identifier: Apache-2.0
import { createHash, createPublicKey, verify } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { pathToFileURL } from 'node:url';

const boardDid = 'did:web:csoai.org#board-attestation-1';
const boardKey = 'k2fPWb6ctyu8l5at8FYgHsHFit_qoT-DssW3VNbCAXA';
const origin = 'https://councilof.ai';
const sources = {
  board: origin + '/api/gspc',
  corrections: origin + '/api/corrections',
  index: origin + '/measurement-capsules/v0.2/index.json',
  indexSignature: origin + '/measurement-capsules/v0.2/index.signed.json',
  anchors: origin + '/measurement-capsules/v0.2/anchors.json',
  proof: origin + '/measurement-capsules/v0.2/index.json.ots',
  did: 'https://csoai.org/.well-known/did.json'
};
const unsignedLedgerFields = [
  'signature', 'signature_state', 'signature_check', 'correction_latency', 'note', 'fix_requires'
];
const sourceStates = new Set(['FRESH','NOT_UPDATED','CARRIED','ABSENT']);
const timestampStates = new Set(['PENDING_CALENDAR_COMMITMENT','BITCOIN_ATTESTED']);
const sha = bytes => createHash('sha256').update(bytes).digest('hex');

function canonical(value, ascii = false) {
  const quote = text => {
    const json = JSON.stringify(text);
    return ascii ? json.replace(/[^\x00-\x7f]/g, c =>
      '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0')) : json;
  };
  if (Array.isArray(value)) return '[' + value.map(v => canonical(v, ascii)).join(',') + ']';
  if (value && typeof value === 'object') {
    return '{' + Object.keys(value).sort().map(key =>
      quote(key) + ':' + canonical(value[key], ascii)).join(',') + '}';
  }
  return quote(value);
}

function pinnedKey(did) {
  const method = did.verificationMethod?.find(k => k.id === boardDid);
  const jwk = method?.publicKeyJwk;
  if (did.id !== 'did:web:csoai.org' || method?.controller !== did.id ||
      !did.assertionMethod?.includes(boardDid) || jwk?.kty !== 'OKP' ||
      jwk.crv !== 'Ed25519' || jwk.x !== boardKey) {
    throw new Error('Board key or assertion scope differs from this pinned receiver');
  }
  return createPublicKey({ key: jwk, format: 'jwk' });
}

function verified(key, message, sig) {
  return typeof sig === 'string' && /^[a-f0-9]{128}$/i.test(sig) &&
    verify(null, Buffer.from(message), key, Buffer.from(sig, 'hex'));
}

function verifyBoard(board, key) {
  const {site_attestation: signature, ...body} = board;
  return signature?.signer === boardDid && signature.alg === 'Ed25519' &&
    verified(key, canonical(body), signature.sig);
}

function verifyCorrections(corrections, key) {
  const signature = corrections.signature;
  const ledgerBody = Object.fromEntries(Object.entries(corrections)
    .filter(([name]) => !unsignedLedgerFields.includes(name)));
  const digest = sha(canonical(ledgerBody, true));
  return signature?.did === boardDid && signature.id === digest &&
    signature.attestation?.content_id === digest &&
    verified(key, canonical(signature.attestation, true), signature.signature);
}

export function snapshotChecks(did) {
  const key = pinnedKey(did);
  return {
    board: value => verifyBoard(value, key),
    corrections: value => verifyCorrections(value, key)
  };
}

export function checkIntegrity(input) {
  const key = pinnedKey(input.did);
  const board = verifyBoard(input.board, key);
  const corrections = verifyCorrections(input.corrections, key);
  const {payload, signature} = input.indexSignature;
  const indexDigest = sha(input.indexBytes);
  const index = signature?.did === boardDid && signature.alg === 'Ed25519' &&
    canonical(input.index) === canonical(JSON.parse(input.indexBytes)) &&
    signature.payload_sha256 === sha(canonical(payload)) &&
    payload.artifact?.sha256 === indexDigest &&
    payload.index_root === input.index.index_root &&
    verified(key, canonical(payload), signature.sig_ed25519);
  const anchor = input.anchors;
  const otsPrefix = Buffer.from('004f70656e54696d657374616d7073000050726f6f6600bf89e2e884e892940108', 'hex');
  const proof = anchor.index?.sha256 === indexDigest &&
    anchor.index.index_root === input.index.index_root &&
    sha(input.proof) === anchor.opentimestamps?.proof_sha256 &&
    input.proof.subarray(0, otsPrefix.length).equals(otsPrefix) &&
    input.proof.subarray(otsPrefix.length, otsPrefix.length + 32).toString('hex') === indexDigest;
  return { board: !!board, corrections: !!corrections, index: !!index, proof: !!proof };
}

function exactReference(rows, id) {
  const matches = rows.filter(entry => entry.id === id);
  return matches.length === 1 ? matches[0] : null;
}

export function describeCorrection(id, rows, ledgerVerified) {
  if (!id) return null;
  const row = ledgerVerified ? exactReference(rows, id) : null;
  return {
    id,
    reference: !ledgerVerified ? 'LEDGER_UNVERIFIED' : row ? 'RESOLVED' : 'MISSING_OR_AMBIGUOUS',
    reachedThePublic: typeof row?.reached_the_public === 'boolean' ? row.reached_the_public : null,
    correctionPublishedAt: typeof row?.published_at === 'string' &&
      /^\d{4}-\d{2}-\d{2}(?:T.*Z)?$/.test(row.published_at) ? row.published_at : null,
    sourceStatus: typeof row?.status === 'string' ? row.status : null
  };
}

export function describeAxis(axis, policy, rows, integrity) {
  const map = policy?.held_axes;
  const usable = integrity.board && map && typeof map === 'object' && !Array.isArray(map) &&
    typeof policy.policy_as_of === 'string' &&
    Object.values(map).every(id => typeof id === 'string' && id.length > 0);
  const id = usable && Object.hasOwn(map, axis) ? map[axis] : null;
  return {
    axis,
    quotation: !usable ? 'HOLD_SCOPE_UNKNOWN' : id ? 'QUOTE_HELD' : 'NO_LISTED_HOLD',
    correction: describeCorrection(id, rows, integrity.corrections)
  };
}

export function describeSource(name, index, anchors, integrity) {
  const adapters = index.freshness?.adapters;
  const adapter = integrity.index && adapters && Object.hasOwn(adapters, name) ? adapters[name] : null;
  const anchorState = anchors.opentimestamps?.state;
  return {
    source: name,
    freshness: sourceStates.has(adapter?.state) ? adapter.state : 'UNKNOWN',
    recordedObservationDate: adapter?.last_good_date ?? null,
    indexDate: integrity.index ? index.date : null,
    timestampState: integrity.index && integrity.proof && timestampStates.has(anchorState) ?
      anchorState : 'UNCHECKABLE',
    executionAuthority: null
  };
}

function download(url) {
  const curl = spawnSync('curl', ['--fail', '--silent', '--show-error', '--max-time', '16',
    '--max-filesize', '2000000', '--proto', '=https', url], { maxBuffer: 2100000 });
  if (curl.status !== 0) throw new Error('Required public source unavailable: ' + url);
  return curl.stdout;
}

export function readLiveEvidence() {
  const raw = Object.fromEntries(Object.entries(sources).map(([name,url]) => [name,download(url)]));
  const input = Object.fromEntries(Object.entries(raw).map(([name,bytes]) =>
    [name,name === 'proof' ? bytes : JSON.parse(bytes)]));
  input.indexBytes = raw.index;
  return { raw, input };
}

function runLive() {
  const { raw, input } = readLiveEvidence();
  const integrity = checkIntegrity(input);
  const rows = input.corrections.corrections;
  const policy = input.board.daily_report_quotation;
  const held = (input.board.axes ?? []).map(({axis}) => describeAxis(axis, policy, rows, integrity));
  const adapters = Object.keys(input.index.freshness?.adapters ?? {})
    .map(name => describeSource(name,input.index,input.anchors,integrity));
  const projection = {
    observedAt: new Date().toISOString(), sourceDigests: Object.fromEntries(
      Object.entries(raw).map(([name,bytes]) => [name,sha(bytes)])
    ),
    boardPolicyDate: integrity.board ? policy?.policy_as_of ?? null : null,
    integrity, axes: held, adapters,
    ledgerMetadata: integrity.corrections ? {
      entries: rows.length,
      missingStatus: rows.filter(row => typeof row.status !== 'string').length,
      missingReachedThePublic: rows.filter(row => typeof row.reached_the_public !== 'boolean').length
    } : null,
    timestampScope: 'Proof digest and the detached file commitment are checked. Calendar and Bitcoin attestation are publisher-reported here.',
    receiverScope: 'Read-only first-party replay. NO_LISTED_HOLD provides no publication or execution authority.'
  };
  console.log(JSON.stringify(projection,null,2));
  if (!Object.values(integrity).every(Boolean) ||
      held.some(row => row.quotation === 'HOLD_SCOPE_UNKNOWN' ||
        (row.quotation === 'QUOTE_HELD' && row.correction.reference !== 'RESOLVED'))) {
    process.exitCode = 1;
  }
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (process.argv.length !== 3 || process.argv[2] !== '--live') {
    console.error('Usage: node verify_evidence_receiver.mjs --live');
    process.exitCode = 2;
  } else {
    try { runLive(); } catch (error) {
      console.error(error.message);
      process.exitCode = 1;
    }
  }
}
