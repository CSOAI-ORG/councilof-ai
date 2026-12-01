/**
 * POST /api/board-sign — two callers, one key.
 * Signs a card-v0 payload with Pages secret BOARD_SIGN_KEY_PKCS8_B64.
 * The PKCS8 never leaves Cloudflare. Never logs the key. Not a grade.
 *
 * Caller authentication (the key is the same either way; the response names which):
 *   - GitHub OIDC bearer (a JWT) from an allow-listed workflow — the original path.
 *   - The pod caller token (Pages secret BOARD_SIGN_POD_TOKEN), ruled 2026-09-22 when
 *     GitHub Actions had been disabled on the account for a week and the RunPod pod
 *     became the CI/deploy host. The token is a bearer capability held only on the
 *     pod (mode 600) and in the Pages secret; it is compared by digest, never echoed.
 *     A JWT-shaped bearer is never tried against the pod token, and vice versa.
 */
import { canonicalBytes, signLabelViolation } from "../_lib/cardSign";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body, null, 2), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      "access-control-allow-origin": "*",
    },
  });

const AUD = "https://councilof.ai/api/board-sign";
const ISS = "https://token.actions.githubusercontent.com";
const REPO = "CSOAI-ORG/councilof-ai";
const DID = "did:web:csoai.org#board-attestation-1";

function b64urlToBytes(s: string): Uint8Array {
  const pad = s.replace(/-/g, "+").replace(/_/g, "/");
  const bin = atob(pad + "=".repeat((4 - (pad.length % 4)) % 4));
  return Uint8Array.from(bin, (c) => c.charCodeAt(0));
}

// Canonical form lives in ONE place (functions/_lib/cardSign.ts) — shared with the metered
// endpoints that issue card-v0 leaves, so no two signers can disagree on the preimage.
const canonical = canonicalBytes;

// Which GitHub Actions workflows may ask for a board signature. Two lists:
//  - EXACT_WORKFLOW_REFS (22 Nov 2026): one workflow file at refs/heads/master, compared whole. A branch copy of the
//    file, a longer ref, or a file whose name only contains these words does not match.
//  - allowedWf: the older rule, unchanged by that addition (any ref whose text contains one of the words). Its name
//    and one-line form are read by scripts/sign-attest/workflow-shape.test.mjs and scripts/public_root_workflow.test.mjs.
// The capsule-index entry is the daily measurement-capsule index producer, moved here from oracle-micro-2.
// The daily-report entry (24 Nov 2026) signs a small pointer to the GSPC daily report: schema, date, file name, the
// SHA-256 of the report's exact bytes and signed_at (scripts/daily-report/generate_daily_report.py; the report itself is
// far over the 3 KB cap). scripts/daily-report/check_report.py verifies it under the pinned board key.
export const EXACT_WORKFLOW_REFS: ReadonlySet<string> = new Set([
  "CSOAI-ORG/councilof-ai/.github/workflows/capsule-index-daily.yml@refs/heads/master",
  "CSOAI-ORG/councilof-ai/.github/workflows/silent-change-watch.yml@refs/heads/master",
  "CSOAI-ORG/councilof-ai/.github/workflows/daily-report.yml@refs/heads/master",
  // eee-freeze-fluid (1 Dec 2026): signs the batch record of Every Eval Ever capsules (frozen baseline, then daily deltas).
  "CSOAI-ORG/councilof-ai/.github/workflows/eee-freeze-fluid.yml@refs/heads/master",
  // subject-axes-fluid (1 Dec 2026): signs the batch record of subject-axis re-fetch capsules (frozen, then daily changes).
  "CSOAI-ORG/councilof-ai/.github/workflows/subject-axes-fluid.yml@refs/heads/master",
]);
const allowedWf = ["public-root", "hf-fin-shells", "hf-inference-mill", "auto-eat-sign"];

export function workflowAdmitted(claims: Record<string, unknown>): boolean {
  const jobRef = typeof claims.job_workflow_ref === "string" ? claims.job_workflow_ref : "";
  if (jobRef && EXACT_WORKFLOW_REFS.has(jobRef)) return true;
  const wf = String(claims.job_workflow_ref || claims.workflow || claims.workflow_ref || "");
  return allowedWf.some((w) => wf.includes(w));
}

async function verifyOidc(token: string): Promise<void> {
  const parts = token.split(".");
  if (parts.length !== 3) throw new Error("jwt");
  const header = JSON.parse(new TextDecoder().decode(b64urlToBytes(parts[0]))) as { kid?: string; alg?: string };
  const payload = JSON.parse(new TextDecoder().decode(b64urlToBytes(parts[1]))) as Record<string, unknown>;
  if (header.alg !== "RS256") throw new Error("alg");
  if (payload.iss !== ISS) throw new Error("iss");
  const aud = payload.aud;
  const allowed = new Set([AUD, "https://councilof.ai", "https://github.com/CSOAI-ORG/councilof-ai"]);
  const audList = Array.isArray(aud) ? aud : [aud];
  if (!audList.some((a) => typeof a === "string" && allowed.has(a))) throw new Error("aud");
  if (payload.repository !== REPO) throw new Error("repo");
  if (!workflowAdmitted(payload)) throw new Error("workflow");
  if (typeof payload.exp === "number" && payload.exp * 1000 < Date.now() - 30_000) throw new Error("exp");
  const jwks = (await (await fetch(`${ISS}/.well-known/jwks`)).json()) as { keys: JsonWebKey[] };
  const jwk = jwks.keys.find((k) => (k as JsonWebKey & { kid?: string }).kid === header.kid);
  if (!jwk) throw new Error("kid");
  const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  const ok = await crypto.subtle.verify(
    "RSASSA-PKCS1-v1_5",
    key,
    b64urlToBytes(parts[2]) as BufferSource,
    new TextEncoder().encode(`${parts[0]}.${parts[1]}`),
  );
  if (!ok) throw new Error("sig");
}

type Env = { BOARD_SIGN_KEY_PKCS8_B64: string; BOARD_SIGN_POD_TOKEN?: string };

// Constant-time-by-construction: compare SHA-256 digests of both strings, so neither the
// length nor the position of the first mismatch is observable from timing.
async function podTokenMatches(presented: string, expected: string): Promise<boolean> {
  if (!expected || expected.length < 32 || !presented) return false;
  const enc = new TextEncoder();
  const a = new Uint8Array(await crypto.subtle.digest("SHA-256", enc.encode(presented)));
  const b = new Uint8Array(await crypto.subtle.digest("SHA-256", enc.encode(expected)));
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a[i] ^ b[i];
  return diff === 0;
}

export type SignerAuth = "github-oidc" | "pod-token";

export const onRequestPost: PagesFunction<Env> = async ({ request, env }) => {
  let signerAuth: SignerAuth;
  try {
    const auth = request.headers.get("authorization") || "";
    const tok = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
    if (!tok) return json({ error: "unauthorized", reason: "bearer required (GitHub OIDC JWT or the pod caller token)" }, 401);
    if (tok.split(".").length === 3) {
      await verifyOidc(tok);
      signerAuth = "github-oidc";
    } else if (await podTokenMatches(tok, (env.BOARD_SIGN_POD_TOKEN || "").trim())) {
      signerAuth = "pod-token";
    } else {
      return json({ error: "unauthorized", reason: "pod token rejected" }, 401);
    }
  } catch (e) {
    return json({ error: "unauthorized", reason: "OIDC rejected", detail: String((e as Error).message || e) }, 401);
  }

  const pkcs8b64 = (env.BOARD_SIGN_KEY_PKCS8_B64 || "").trim();
  if (!pkcs8b64) {
    return json({ error: "uncheckable", reason: "BOARD_SIGN_KEY_PKCS8_B64 absent in Pages env" }, 503);
  }

  let body: { payload?: unknown };
  try {
    body = (await request.json()) as { payload?: unknown };
  } catch {
    return json({ error: "bad_request", reason: "JSON body required" }, 400);
  }
  if (!body.payload || typeof body.payload !== "object") {
    return json({ error: "bad_request", reason: "payload object required" }, 400);
  }
  const bytes = canonical(body.payload);
  if (bytes.byteLength > 3072) {
    return json({ error: "bad_request", reason: "payload exceeds 3KB cap" }, 400);
  }
  // G1.3 THIN firewall (2026-09-12): fail closed. A labeled artifact never gets a
  // signature from this endpoint, however it arrived. Mirror: scripts/sign_financial_runs.py.
  const violation = signLabelViolation(new TextDecoder().decode(bytes));
  if (violation) {
    return json(
      {
        error: "refused",
        reason: `payload carries never-sign label ${violation} — THIN/TEMPLATE/specimen is never signed (doctrine lock)`,
        label: violation,
      },
      422,
    );
  }

  try {
    const der = Uint8Array.from(atob(pkcs8b64), (c) => c.charCodeAt(0));
    const key = await crypto.subtle.importKey("pkcs8", der as BufferSource, { name: "Ed25519" }, false, ["sign"]);
    const sig = new Uint8Array(await crypto.subtle.sign({ name: "Ed25519" }, key, bytes as BufferSource));
    const hex = [...sig].map((b) => b.toString(16).padStart(2, "0")).join("");
    return json({
      schema: "csoai.board-sign/0.1",
      did: DID,
      sig_ed25519: hex,
      payload_sha256: [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes as BufferSource))]
        .map((b) => b.toString(16).padStart(2, "0"))
        .join(""),
      signer_auth: signerAuth,
      signed_at: new Date().toISOString(),
      note: "Signed on Pages. PKCS8 never left Cloudflare. Not a certificate.",
    });
  } catch (e) {
    return json({ error: "uncheckable", reason: "sign failed", detail: String((e as Error).name || e) }, 500);
  }
};

export const onRequestOptions: PagesFunction = async () =>
  new Response(null, { status: 204, headers: { "access-control-allow-origin": "*", "access-control-allow-headers": "authorization, content-type" } });
