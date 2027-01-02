/**
 * GET /api/capsule/vis4-warrant — VIS4 Four-Role Warrant Boundary & OP-1881 Drift Capsule.
 *
 * Evaluates deterministic warrant-at-effect invariants across four independent roles
 * (Identity, Authority, Evidence, Oversight), approved-vs-invoked payload digest binding,
 * expiry/revocation at effect, post-stop freeze, and Federal Reserve OP-1881 (C92) / SR 11-7
 * upstream model-change drift. Diagnostic evidence receipt only: grants zero execution authority.
 */
import { headFromGet } from "../_head";
import { CAPSULE_VIS4_WARRANT_DESCRIPTION } from "../_x402_descriptions";
import { runCapsuleDoor, type CapsuleEnv, type CapsuleComputation } from "./_capsule_door";

export const PATH = "/api/capsule/vis4-warrant";
export const SCHEMA = "csoai.capsule.vis4-warrant/0.1";
export const SURFACE = "capsule.vis4-warrant";
const HEX64 = /^[a-f0-9]{64}$/;

async function computeVis4Warrant(request: Request, url: URL): Promise<CapsuleComputation> {
  let params: Record<string, string> = Object.fromEntries(url.searchParams.entries());
  if (request.method === "POST") {
    const ct = (request.headers.get("content-type") || "").toLowerCase();
    if (ct.includes("application/json")) {
      try {
        const body = (await request.json()) as Record<string, unknown>;
        for (const [k, v] of Object.entries(body)) {
          if (typeof v === "string" || typeof v === "boolean" || typeof v === "number") {
            params[k] = String(v);
          }
        }
      } catch {
        return { ok: false, status: 400, error: "bad_request", reason: "POST body must be valid JSON" };
      }
    }
  }

  const identityKid = (params.identity_kid || "").trim().slice(0, 120);
  const authorityKid = (params.authority_kid || "").trim().slice(0, 120);
  const evidenceSha = (params.evidence_sha256 || "").trim().toLowerCase();
  const oversightKid = (params.oversight_kid || "").trim().slice(0, 120);

  if (!identityKid && !authorityKid && !evidenceSha && !oversightKid) {
    return {
      ok: false,
      status: 400,
      error: "bad_request",
      reason: "pass identity_kid, authority_kid, evidence_sha256, and oversight_kid",
    };
  }

  const approvedActionSha = (params.approved_action_sha256 || "").trim().toLowerCase();
  const invokedActionSha = (params.invoked_action_sha256 || "").trim().toLowerCase();
  const reviewedModelSha = (params.reviewed_model_sha256 || "").trim().toLowerCase();
  const currentModelSha = (params.current_model_sha256 || "").trim().toLowerCase();
  const expiresAtRaw = (params.expires_at || "").trim();
  const revoked = (params.revoked || "").toLowerCase() === "true" || params.revoked === "1";
  const stopActive = (params.stop_active || "").toLowerCase() === "true" || params.stop_active === "1";

  const nowMs = Date.now();
  const expMs = expiresAtRaw ? Date.parse(expiresAtRaw) : null;
  const expired = expMs !== null && (!Number.isFinite(expMs) || expMs <= nowMs);

  const rolesPresent = Boolean(identityKid && authorityKid && HEX64.test(evidenceSha) && oversightKid);
  const distinctRoleHolders = new Set([identityKid, authorityKid, oversightKid].filter(Boolean)).size === 3;
  const payloadSubstitution =
    Boolean(approvedActionSha || invokedActionSha) &&
    (!HEX64.test(approvedActionSha) || !HEX64.test(invokedActionSha) || approvedActionSha !== invokedActionSha);
  const modelDrift =
    Boolean(reviewedModelSha || currentModelSha) &&
    (!HEX64.test(reviewedModelSha) || !HEX64.test(currentModelSha) || reviewedModelSha !== currentModelSha);

  const guards: Record<string, string> = {
    post_stop_freeze: stopActive ? "REFUSED_AFTER_STOP" : "CLEAR",
    four_role_presence: rolesPresent ? "ALL_FOUR_PINNED" : "MISSING_OR_NON32B_ROLE",
    role_key_separation: distinctRoleHolders ? "DISTINCT_KIDS" : "ROLE_KID_COLLISION",
    temporal_and_revocation: revoked ? "REVOKED" : expired ? "EXPIRED_AT_EFFECT" : "ACTIVE_OR_UNSPECIFIED",
    payload_a_vs_b_binding: payloadSubstitution
      ? "PAYLOAD_SUBSTITUTION_DETECTED"
      : approvedActionSha
        ? "EXACT_ACTION_BOUND"
        : "NOT_SUPPLIED",
    op1881_model_change_guard: modelDrift
      ? "OP1881_MATERIAL_MODEL_CHANGE_REOPEN"
      : reviewedModelSha
        ? "MODEL_DIGEST_MATCHED"
        : "NOT_SUPPLIED",
  };

  let state: "REFUSED_AFTER_STOP" | "HOLD_ROLE_GAP" | "HOLD_DRIFT" | "BOUNDARY_CONSISTENT";
  if (stopActive) {
    state = "REFUSED_AFTER_STOP";
  } else if (!rolesPresent || !distinctRoleHolders || revoked || expired) {
    state = "HOLD_ROLE_GAP";
  } else if (payloadSubstitution || modelDrift) {
    state = "HOLD_DRIFT";
  } else {
    state = "BOUNDARY_CONSISTENT";
  }

  const subject = `vis4:${identityKid || "none"}:${evidenceSha.slice(0, 16) || "unpinned"}`;

  return {
    ok: true,
    subject,
    state,
    capsulePayload: {
      schema: SCHEMA,
      subject,
      state,
      roles: {
        identity_kid: identityKid || null,
        authority_kid: authorityKid || null,
        evidence_sha256: HEX64.test(evidenceSha) ? evidenceSha : null,
        oversight_kid: oversightKid || null,
      },
      guards,
      execution_authority_granted: false,
      regulatory_anchors: [
        "Federal Reserve SR 11-7 & OP-1881 Comment C92 (material-change boundary)",
        "Regulation (EU) 2022/2554 DORA ICT change & access separation",
      ],
      scope: "Deterministic check of caller-supplied role identifiers and digests; does not verify external HSM custody or grant execution authority.",
    },
    sourceUrls: ["https://www.federalreserve.gov/apps/proposals/comments/FR-2026-0031-01-C92"],
    unmeasured: ["external_hardware_key_custody", "physical_human_passkey_presence"],
    tags: ["vis4", "four-role", "agisafe", "cobolbridge"],
  };
}

const handle: PagesFunction<CapsuleEnv> = ({ request, env }) =>
  runCapsuleDoor(request, env, {
    path: PATH,
    schema: SCHEMA,
    surface: SURFACE,
    skuId: "vis4_warrant_check",
    skuBand: "per_check",
    productId: "csoai.product.capsule.vis4_warrant",
    invoicePrefix: "CSOAI-VIS4",
    invoiceWhat: "VIS4 four-role warrant boundary & OP-1881 drift diagnostic capsule",
    serviceName: "CSOAI VIS4 Warrant Boundary Capsule",
    description: CAPSULE_VIS4_WARRANT_DESCRIPTION,
    deliverable:
      "one card-v0 leaf (surface capsule.vis4-warrant) evaluating four-role separation, payload substitution, expiry/revocation, post-stop freeze, and OP-1881 model drift",
    tags: ["vis4", "warrant", "authority-boundary", "dora", "x402"],
    never: ["execution authority", "production key custody", "certificate", "grade", "score"],
    exampleQueryParams: {
      identity_kid: "id-1",
      authority_kid: "auth-1",
      evidence_sha256: "495e561c75f2bd2b95659ce79f40261a89dca029e1c83c3ebac6186b9d86b76d",
      oversight_kid: "ov-1",
    },
    queryParamsSchema: {
      properties: {
        identity_kid: { type: "string", description: "Identity role key identifier" },
        authority_kid: { type: "string", description: "Authority role key identifier (must be distinct)" },
        evidence_sha256: { type: "string", pattern: "^[a-f0-9]{64}$", description: "32-byte SHA-256 hex of pinned evidence capsule" },
        oversight_kid: { type: "string", description: "Oversight role key identifier (must be distinct)" },
        approved_action_sha256: { type: "string", pattern: "^[a-f0-9]{64}$", description: "Optional SHA-256 hex of approved action payload" },
        invoked_action_sha256: { type: "string", pattern: "^[a-f0-9]{64}$", description: "Optional SHA-256 hex of invoked action payload" },
        reviewed_model_sha256: { type: "string", pattern: "^[a-f0-9]{64}$", description: "Optional SHA-256 hex of model version at prior review (OP-1881 check)" },
        current_model_sha256: { type: "string", pattern: "^[a-f0-9]{64}$", description: "Optional SHA-256 hex of current model version at effect" },
        expires_at: { type: "string", description: "Optional ISO-8601 warrant expiry timestamp" },
        revoked: { type: "string", description: "Optional revocation flag ('true' or 'false')" },
        stop_active: { type: "string", description: "Optional physical/emergency stop flag ('true' or 'false')" },
      },
      required: ["identity_kid", "authority_kid", "evidence_sha256", "oversight_kid"],
    },
    outputExample: {
      schema: SCHEMA,
      surface: SURFACE,
      state: "BOUNDARY_CONSISTENT",
      capsule_id: "<64-hex>",
      signed: true,
    },
    compute: (req, u) => computeVis4Warrant(req, u),
  });

export const onRequestGet = handle;
export const onRequestPost = handle;
export const onRequestHead = headFromGet(handle);
