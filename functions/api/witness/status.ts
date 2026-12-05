/**
 * GET /api/witness/status?sha256=<64hex> — free, always. The state of one witnessed digest:
 *
 *   unknown    404  never queued here (paid issuance is currently quarantined)
 *   queued     200  settled + timestamped, waiting for the next hourly public root
 *   witnessed  200  the root as_of + merkle root that first carried it, the leaf's card sha256,
 *                   the /api/proof inclusion path, the RFC-3161 reply, and the ONE root's anchors
 *                   (Rekor logIndex / OTS path) from interop/root-witness-latest.json when that
 *                   sidecar binds the exact served root bytes and that root lists the card.
 *   NOT_YET    503  WITNESS_KV not bound
 *
 * Existence of a digest only. Never the bytes, never the URL, never a verdict.
 */
import { ENTRY_SCHEMA, PRESUMPTION, SHA_RE, WITNESS_SCHEMA, json, kvKey, publicView, type WitnessEntry } from "../_witness";
import { sha256Hex } from "../../_lib/cardSign";
import { headFromGet } from "../_head";

type Env = { WITNESS_KV?: KVNamespace };

type RootWitness = {
  as_of?: string;
  artifact?: { merkle_root?: string; sha256?: string; as_of?: string };
  witnesses?: { rekor?: Record<string, unknown>; ots?: Record<string, unknown>; eas_base?: Record<string, unknown> };
};

type LiveRoot = { as_of?: string; merkle_root?: string; card_sha256?: string[] };

async function readLiveRoot(url: string): Promise<{ root: LiveRoot; sha256: string } | null> {
  try {
    const response = await fetch(url);
    if (!response.ok) return null;
    const bytes = new Uint8Array(await response.arrayBuffer());
    const root = JSON.parse(new TextDecoder().decode(bytes)) as LiveRoot | null;
    if (!root || typeof root !== "object" || Array.isArray(root)) return null;
    return { root, sha256: await sha256Hex(bytes) };
  } catch {
    return null;
  }
}

async function readJson<T>(url: string): Promise<T | null> {
  try {
    const r = await fetch(url);
    if (!r.ok) return null;
    return (await r.json()) as T;
  } catch {
    return null;
  }
}

export const onRequestGet: PagesFunction<Env> = async ({ request, env }) => {
  const url = new URL(request.url);
  const origin = url.origin;
  const sha256 = (url.searchParams.get("sha256") || "").trim().toLowerCase();
  if (!SHA_RE.test(sha256)) return json({ schema: WITNESS_SCHEMA, error: "bad_request", reason: "sha256: 64 lowercase hex chars" }, 400);
  if (!env.WITNESS_KV) return json({ schema: WITNESS_SCHEMA, status: "NOT_YET", reason: "WITNESS_KV not bound", sha256 }, 503);

  let entry: WitnessEntry | null = null;
  try {
    entry = (await env.WITNESS_KV.get(kvKey(sha256), "json")) as WitnessEntry | null;
  } catch (e) {
    return json({ schema: WITNESS_SCHEMA, status: "UNCHECKABLE", reason: `queue read failed: ${(e as Error).message}`, sha256 }, 503);
  }
  if (!entry || entry.schema !== ENTRY_SCHEMA) {
    return json({
      schema: WITNESS_SCHEMA,
      status: "unknown",
      sha256,
      issuance: {
        status: "UNAVAILABLE",
        lifecycle: "QUARANTINED_PRE_RELEASE",
        route: `${origin}/api/witness`,
      },
      note: "Never queued on this rail. Paid witness issuance is unavailable until exact-byte root, signature, Rekor and OpenTimestamps release gates pass; verification stays free.",
    }, 404);
  }

  const view = publicView(entry);
  const base = { schema: WITNESS_SCHEMA, ...view, presumption: PRESUMPTION, verify_hints: [`${origin}/signed/HOW-TO-VERIFY-ROOT.md`, "openssl ts -reply -in <rfc3161 reply, base64-decoded> -text", `openssl ts -verify -digest ${sha256} -in <reply> -CAfile <the TSA's published chain>`] };
  if (entry.status !== "witnessed" || !entry.witnessed) {
    return json({ ...base, next_root: "hourly (public-root workflow, minute 7); the writer signs the leaf and marks this entry with the root's as_of + merkle root" });
  }

  const w = entry.witnessed;
  const sidecarUrl = `${origin}/interop/root-witness-latest.json`;
  const [live, side] = await Promise.all([readLiveRoot(`${origin}/root.json`), readJson<RootWitness>(sidecarUrl)]);
  const root = live?.root;
  const leaves = root?.card_sha256;
  const inLiveRoot = Array.isArray(leaves) && leaves.every((leaf) => typeof leaf === "string" && SHA_RE.test(leaf))
    ? leaves.includes(w.card_sha256)
    : null;
  const attachesToLiveRoot = live && side?.artifact && inLiveRoot === true &&
    side.artifact.sha256 === live.sha256 &&
    typeof root?.merkle_root === "string" && SHA_RE.test(root.merkle_root) && side.artifact.merkle_root === root.merkle_root &&
    typeof root.as_of === "string" && root.as_of.length > 0 && side.artifact.as_of === root.as_of;
  const ots = side?.witnesses?.ots;
  const anchors =
    w.anchors && Object.keys(w.anchors).length
      ? { source: "recorded at first inclusion", ...w.anchors }
      : attachesToLiveRoot
        ? { source: `${sidecarUrl} (current root)`, merkle_root: root.merkle_root, root_sha256: live.sha256, rekor: side.witnesses?.rekor ?? null, ots: ots?.subject_sha256 === live.sha256 ? ots : null, eas_base: side.witnesses?.eas_base ?? null }
        : { status: "PENDING", reason: "The current root and sidecar did not establish byte-bound anchors for this card.", pointer: `${origin}/interop/root-witness-pointer.json` };

  return json({
    ...base,
    root: { first_as_of: w.root_as_of, first_merkle_root: w.merkle_root, live_as_of: root?.as_of || null, live_merkle_root: root?.merkle_root || null, card_in_live_root: inLiveRoot },
    card: { sha256: w.card_sha256, url: w.card_url.startsWith("http") ? w.card_url : `${origin}${w.card_url}`, proof: w.proof_url.startsWith("http") ? w.proof_url : `${origin}${w.proof_url}`, inclusion_free: `${origin}/api/proof?sha=${w.card_sha256}` },
    anchors,
  });
};

// HEAD answers what GET answers, with no body (functions/api/_head.ts); without it a HEAD falls
// through to a 404. Ratchet: functions/api/_head.coverage.test.ts.
export const onRequestHead = headFromGet(onRequestGet);
