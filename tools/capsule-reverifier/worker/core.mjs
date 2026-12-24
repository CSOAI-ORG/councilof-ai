// Independent re-verification of the published measurement-capsule index (JavaScript path).
// Same checks and the same "comparable" object as capsule_reverify.py, written separately.
// Reads public files only, signs nothing. Same organisation as the producer: a second code
// path, not an independent party.
import { createHash } from "node:crypto";
import { Buffer } from "node:buffer";

export const SCHEMA = "research.capsule-reverification/0.1";
export const IMPL = "javascript";
const BASE = "https://councilof.ai";
const INDEX_DIR = "/measurement-capsules/v0.2/";
const DID_URL = "https://csoai.org/.well-known/did.json";
const KEY_ID = "#board-attestation-1";
const PINNED_KEY_SHA256 = "2445d48dbe7c12dc2e371ff938e4a881c7b174dac683d312aa520f2b217fe581"; // sha256 of the raw Ed25519 public key, read 2026-12-04
const SAMPLE_PER_BATCH = 16;
const enc = new TextEncoder(), dec = new TextDecoder();

const sha = (...parts) => { const h = createHash("sha256"); for (const p of parts) h.update(p); return h.digest(); };
const hx = (b) => createHash("sha256").update(b).digest("hex");
const toHex = (b) => Buffer.from(b).toString("hex");
const fromHex = (s) => Buffer.from(s, "hex");
const ONE = Buffer.from([1]), ZERO = Buffer.from([0]);

async function get(url) {
  const r = await fetch(url, { headers: { "User-Agent": "capsule-reverify/0.1 (+https://councilof.ai)" } });
  if (!r.ok) throw new Error("HTTP " + r.status + " " + url);
  return new Uint8Array(await r.arrayBuffer());
}
async function gunzip(bytes) {
  const s = new Response(bytes).body.pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(s).arrayBuffer());
}
// canonical JSON for the signed payloads and the comparable object: sorted keys, compact
function canon(v) {
  if (Array.isArray(v)) return "[" + v.map(canon).join(",") + "]";
  if (v && typeof v === "object") return "{" + Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + canon(v[k])).join(",") + "}";
  return JSON.stringify(v);
}
async function edVerify(pub, msg, sig) {
  try {
    const key = await crypto.subtle.importKey("raw", pub, { name: "Ed25519" }, false, ["verify"]);
    return await crypto.subtle.verify({ name: "Ed25519" }, key, sig, msg);
  } catch (e) { return false; }
}

// RFC 9162
const split = (n) => { let k = 1; while (k * 2 < n) k *= 2; return k; };
class Tree {
  constructor(leaves) { this.L = leaves; this.c = new Map(); }
  mth(lo, hi) {
    if (hi - lo === 1) return this.L[lo];
    const key = lo * 16777216 + hi;
    let v = this.c.get(key);
    if (!v) { const k = split(hi - lo); v = sha(ONE, this.mth(lo, lo + k), this.mth(lo + k, hi)); this.c.set(key, v); }
    return v;
  }
  root() { return this.L.length ? this.mth(0, this.L.length) : sha(Buffer.alloc(0)); }
  path(m) {
    const st = []; let lo = 0, hi = this.L.length;
    while (hi - lo > 1) {
      const k = split(hi - lo);
      if (m < lo + k) { st.push(this.mth(lo + k, hi)); hi = lo + k; } else { st.push(this.mth(lo, lo + k)); lo = lo + k; }
    }
    return st.reverse();
  }
}
function verifyPath(leafHash, index, size, path, root) {
  if (index >= size) return false;
  let fn = index, sn = size - 1, r = leafHash;
  for (const p of path) {
    if (sn === 0) return false;
    if ((fn & 1) || fn === sn) {
      r = sha(ONE, p, r);
      if (!(fn & 1)) while (!(fn & 1) && fn !== 0) { fn = Math.floor(fn / 2); sn = Math.floor(sn / 2); }
    } else r = sha(ONE, r, p);
    fn = Math.floor(fn / 2); sn = Math.floor(sn / 2);
  }
  return sn === 0 && Buffer.compare(r, root) === 0;
}
function otherSize(leafHash, index, size, path, root) {
  for (let n2 = size + 1; n2 < 2 * size + 2; n2++) if (verifyPath(leafHash, index, n2, path, root)) return n2;
  for (let n2 = size - 1; n2 > index; n2--) if (verifyPath(leafHash, index, n2, path, root)) return n2;
  return null;
}

// One compact JSON line: find the top-level member `key`; return its string value and the
// line with that member removed (the capsule_id pre-image).
function stripTopLevelMember(line, needle) {
  const n = line.length; let depth = 0, i = 0, inStr = false;
  while (i < n) {
    const c = line[i];
    if (inStr) { if (c === 0x5c) { i += 2; continue; } if (c === 0x22) inStr = false; i++; continue; }
    if (c === 0x22) {
      let match = depth === 1;
      if (match) for (let k = 0; k < needle.length; k++) if (line[i + k] !== needle[k]) { match = false; break; }
      if (match) {
        let j = i + needle.length, d2 = 0, s2 = false;
        while (j < n) {
          const ch = line[j];
          if (s2) { if (ch === 0x5c) { j += 2; continue; } if (ch === 0x22) s2 = false; }
          else if (ch === 0x22) s2 = true;
          else if (ch === 0x7b || ch === 0x5b) d2++;
          else if (ch === 0x7d || ch === 0x5d) { if (d2 === 0) break; d2--; }
          else if (ch === 0x2c && d2 === 0) break;
          j++;
        }
        const value = dec.decode(line.subarray(i + needle.length + 1, j - 1));
        let pre;
        if (line[j] === 0x2c) pre = Buffer.concat([line.subarray(0, i), line.subarray(j + 1)]);
        else if (line[i - 1] === 0x2c) pre = Buffer.concat([line.subarray(0, i - 1), line.subarray(j)]);
        else pre = Buffer.concat([line.subarray(0, i), line.subarray(j)]);
        return { value, pre };
      }
      inStr = true;
    } else if (c === 0x7b || c === 0x5b) depth++;
    else if (c === 0x7d || c === 0x5d) depth--;
    i++;
  }
  return null;
}
function splitLines(buf) {
  const out = []; let s = 0;
  for (let i = 0; i < buf.length; i++) if (buf[i] === 0x0a) { out.push(buf.subarray(s, i)); s = i + 1; }
  return { lines: out, tailOk: s === buf.length };
}

export async function reverify(runtime = {}) {
  const checks = [];
  const chk = (id, ok, detail = "") => checks.push({ id, ok: !!ok, detail });
  const d = BASE + INDEX_DIR;
  const indexB = await get(d + "index.json"); const index = JSON.parse(dec.decode(indexB));
  const signed = JSON.parse(dec.decode(await get(d + "index.signed.json"))); const payload = signed.payload;
  const downloads = JSON.parse(dec.decode(await get(d + "downloads.json")));
  const didj = JSON.parse(dec.decode(await get(DID_URL)));
  const vm = didj.verificationMethod.filter((v) => v.id.endsWith(KEY_ID));
  const pub = vm.length ? Buffer.from(vm[0].publicKeyJwk.x, "base64url") : Buffer.alloc(0);
  chk("key.live-equals-pinned", hx(pub) === PINNED_KEY_SHA256, hx(pub).slice(0, 16));
  const indexSha = hx(indexB);
  chk("index.sha256-equals-signed", indexSha === payload.artifact.sha256 && indexSha === downloads.index_sha256);
  const sigOk = async (s) => {
    const msg = enc.encode(canon(s.payload));
    return hx(msg) === s.signature.payload_sha256 && (await edVerify(pub, msg, fromHex(s.signature.sig_ed25519)));
  };
  chk("index.signature", await sigOk(signed));
  const sum = index.batches.reduce((a, b) => a + b.n_capsules, 0);
  chk("index.signed-counts", payload.n_batches === index.batches.length && payload.batches.length === index.batches.length
    && payload.n_capsules_total === index.n_capsules_total && index.n_capsules_total === sum);

  const allIds = [], rows = []; let nIdsOk = 0, nLines = 0;
  const samp = { paths: 0, verify_at_signed_size: 0, also_verify_at_other_size: 0, other_size_rejected_by_rule: 0, other_index_at_signed_size_accepted: 0 };
  const needle = enc.encode('"capsule_id":');
  for (let bi = 0; bi < index.batches.length; bi++) {
    const b = index.batches[bi], dl = downloads.batches[bi], sb = payload.batches[bi];
    const name = dl.paths["record.json"].split("/").slice(-2)[0];
    const recB = await get(BASE + dl.paths["record.json"]); const rec = JSON.parse(dec.decode(recB));
    const rsig = JSON.parse(dec.decode(await get(BASE + dl.paths["record.signed.json"])));
    const gz = await get(BASE + dl.paths["capsules.jsonl.gz"]);
    const { lines, tailOk } = splitLines(await gunzip(gz));
    const ids = []; let okIds = 0;
    for (const ln of lines) {
      const r = stripTopLevelMember(ln, needle);
      const cid = r ? r.value : "";
      ids.push(cid);
      if (r && hx(r.pre) === cid) okIds++;
    }
    nIdsOk += okIds; nLines += lines.length;
    const t = new Tree(ids.map((c) => sha(ZERO, fromHex(c)))); const root = t.root(); const rootHex = toHex(root);
    const nSigned = sb[1];
    let sorted = true; for (let i = 0; i + 1 < ids.length; i++) if (!(ids[i] < ids[i + 1])) { sorted = false; break; }
    const recSha = hx(recB), gzSha = hx(gz);
    const row = {
      batch: name, n_signed: nSigned, lines: lines.length, root: rootHex,
      "record-sha": recSha === b.record_sha256 && recSha === sb[3],
      "record-signature": await sigOk(rsig),
      "file-sha": gzSha === rec.capsules_file.sha256 && gzSha === b.capsules_sha256,
      "count": tailOk && lines.length === rec.n_capsules && lines.length === b.n_capsules && lines.length === nSigned,
      "sorted-distinct": sorted,
      "capsule-ids": okIds === lines.length,
      "root-match": rootHex === rec.merkle_root && rootHex === b.merkle_root && rootHex === sb[2],
    };
    for (const k of ["record-sha", "record-signature", "file-sha", "count", "sorted-distinct", "capsule-ids", "root-match"]) chk("batch." + name + "." + k, row[k]);
    const n = ids.length; const seed = parseInt(hx(enc.encode(payload.artifact.sha256 + name)).slice(0, 12), 16);
    for (let j = 0; j < Math.min(SAMPLE_PER_BATCH, n); j++) {
      const m = (seed + j * 2654435761) % n;
      const p = t.path(m), lh = t.L[m]; samp.paths++;
      if (verifyPath(lh, m, nSigned, p, root)) samp.verify_at_signed_size++;
      const alt = otherSize(lh, m, n, p, root);
      if (alt !== null) { samp.also_verify_at_other_size++; if (alt !== nSigned) samp.other_size_rejected_by_rule++; }
      if (n > 1 && verifyPath(lh, (m + 1) % n, nSigned, p, root)) samp.other_index_at_signed_size_accepted++;
    }
    rows.push(row); for (const c of ids) allIds.push(c);
  }
  const u = allIds.slice().sort();
  chk("index.union-distinct", new Set(u).size === u.length && u.length === payload.n_capsules_total);
  const idxRoot = toHex(new Tree(u.map((c) => sha(ZERO, fromHex(c)))).root());
  chk("index.index-root", idxRoot === index.index_root && idxRoot === payload.index_root);
  const br = rows.map((r) => r.root).sort();
  const brRoot = toHex(new Tree(br.map((c) => sha(ZERO, fromHex(c)))).root());
  chk("index.root-over-batch-roots", brRoot === index.root_over_batch_merkle_roots && brRoot === payload.root_over_batch_merkle_roots);
  chk("size-rule.paths-verify-at-signed-size", samp.verify_at_signed_size === samp.paths);
  chk("size-rule.other-size-rejected", samp.other_size_rejected_by_rule === samp.also_verify_at_other_size);
  chk("size-rule.no-other-index-at-signed-size", samp.other_index_at_signed_size_accepted === 0);

  const now = new Date(); const failed = checks.filter((c) => !c.ok).map((c) => c.id);
  const comparable = {
    index_sha256: indexSha, n_capsules_total: u.length, capsule_ids_recomputed: nIdsOk,
    batches: rows.map((r) => [r.batch, r.lines, r.root]),
    checks: checks.map((c) => [c.id, c.ok]).sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0)),
    size_rule_sample: samp,
  };
  return {
    schema: SCHEMA,
    what_this_is: "A recomputation of the published capsule index from its public files by a second code path of the same organisation. It checks bytes, digests, roots, counts and signatures. It says nothing about whether any measurement is correct.",
    run_at: now.toISOString().replace(/\.\d+Z$/, "Z"),
    runtime: Object.assign({ impl: IMPL }, runtime),
    source: BASE + INDEX_DIR,
    index: { as_of: index.as_of, age_days: Math.round(((now - new Date(index.as_of)) / 864e5) * 100) / 100, chain_seq: index.chain_seq ?? null, gap_days: index.gap_days ?? null },
    outcome: failed.length ? "MISMATCH" : "MATCH",
    checks_total: checks.length, checks_matching: checks.length - failed.length, checks_not_matching: failed,
    capsules: { lines: nLines, capsule_ids_recomputed: nIdsOk },
    size_rule_sample: samp,
    comparable,
    comparable_sha256: hx(enc.encode(canon(comparable))),
    checks,
  };
}
