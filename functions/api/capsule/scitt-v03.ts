/**
 * GET /api/capsule/scitt-v03 — SCITT v0.3 measurement & supersession capsule door.
 *
 * Binds one subject claim digest under scitt.measurement-capsule/0.3
 * (draft-templeman-scitt-measurement-capsule-02), computes the RFC 8785 canonical digest and
 * RFC 9162 Merkle leaf hash (SHA-256(0x00 || JCS)), enforces strict 32-byte digest validation
 * (CCF -08 input-length guard), separates source_record_sha256 from supersedes_capsule_id, and
 * evaluates Federal Reserve OP-1881 (C92) / NAIC AIRES v5 (#33) material-change review reopen state.
 * Registers no SCITT transparency log entry (/.well-known/scitt-configuration remains NOT_OPERATED).
 */
import { headFromGet } from "../_head";
import { CAPSULE_SCITT_V03_DESCRIPTION } from "../_x402_descriptions";
import { canonicalBytes, sha256Hex } from "../../_lib/cardSign";
import { runCapsuleDoor, type CapsuleEnv, type CapsuleComputation } from "./_capsule_door";

export const PATH = "/api/capsule/scitt-v03";
export const SCHEMA = "scitt.measurement-capsule/0.3";
export const SURFACE = "capsule.scitt-v03";
const HEX64 = /^[a-f0-9]{64}$/;

async function rfc9162LeafHex(jcsBytes: Uint8Array): Promise<string> {
  const preimage = new Uint8Array(1 + jcsBytes.byteLength);
  preimage[0] = 0x00;
  preimage.set(jcsBytes, 1);
  return sha256Hex(preimage);
}

async function computeScittV03(request: Request, url: URL): Promise<CapsuleComputation> {
  let params: Record<string, string> = Object.fromEntries(url.searchParams.entries());
  if (request.method === "POST") {
    const ct = (request.headers.get("content-type") || "").toLowerCase();
    if (ct.includes("application/json")) {
      try {
        const body = (await request.json()) as Record<string, unknown>;
        for (const [k, v] of Object.entries(body)) {
          if (typeof v === "string") params[k] = v;
        }
      } catch {
        return { ok: false, status: 400, error: "bad_request", reason: "POST body must be valid JSON" };
      }
    }
  }

  const subject = (params.subject || "").trim().slice(0, 240);
  const claimRaw = (params.claim_sha256 || "").trim().toLowerCase();
  const reviewRaw = (params.review_evidence_sha256 || "").trim().toLowerCase();
  const sourceRecordRaw = (params.source_record_sha256 || "").trim().toLowerCase();
  const supersedesRaw = (params.supersedes_capsule_id || "").trim().toLowerCase();

  if (!subject) {
    return { ok: false, status: 400, error: "bad_request", reason: "pass subject=<subject URI or identifier>" };
  }
  if (!claimRaw) {
    return { ok: false, status: 400, error: "bad_request", reason: "pass claim_sha256=<64-char lowercase hex digest>" };
  }

  // CCF -08 strict 32-byte (64-hex) input-length check: never truncate or pad malformed digests.
  const claim32Valid = HEX64.test(claimRaw);
  const review32Valid = !reviewRaw || HEX64.test(reviewRaw);
  const source32Valid = !sourceRecordRaw || HEX64.test(sourceRecordRaw);
  const supersedes32Valid = !supersedesRaw || HEX64.test(supersedesRaw);

  // Correction delta: source_record_sha256 and supersedes_capsule_id are distinct namespaces.
  const lineageConflated = Boolean(sourceRecordRaw && supersedesRaw && sourceRecordRaw === supersedesRaw);

  let state: "CONSISTENT" | "REOPEN_REQUIRED" | "HOLD_UNCOMMITTED" | "UNCHECKABLE";
  const holds: string[] = [];
  if (!claim32Valid || !review32Valid || !source32Valid || !supersedes32Valid) {
    state = "HOLD_UNCOMMITTED";
    holds.push("CCF08_NON_32BYTE_DIGEST_REJECTED");
  } else if (lineageConflated) {
    state = "HOLD_UNCOMMITTED";
    holds.push("LINEAGE_CONFLATION_SOURCE_EQUALS_PREDECESSOR_CAPSULE");
  } else if (reviewRaw && reviewRaw !== claimRaw) {
    // Federal Reserve OP-1881 (C92) material-model-change rule: prior review cannot be assumed current when underlying digest changed.
    state = "REOPEN_REQUIRED";
    holds.push("OP1881_C92_MATERIAL_CHANGE_PRIOR_REVIEW_STALE");
  } else {
    state = "CONSISTENT";
  }

  const coreV03: Record<string, unknown> = {
    schema: SCHEMA,
    kind: supersedesRaw ? "operations.correction" : "measurement.claim_digest",
    subject_id: subject,
    claim_sha256: claim32Valid ? claimRaw : null,
    measurement_state: state,
    ccf_32byte_guard: {
      claim_32b_ok: claim32Valid,
      review_32b_ok: review32Valid,
      source_record_32b_ok: source32Valid,
      supersedes_capsule_32b_ok: supersedes32Valid,
    },
    correction_lineage: {
      source_record_sha256: source32Valid && sourceRecordRaw ? sourceRecordRaw : null,
      supersedes_capsule_id: supersedes32Valid && supersedesRaw ? supersedesRaw : null,
      namespaces_distinct: !lineageConflated,
    },
    regulatory_reopen_check: {
      docket_anchors: [
        "Federal Reserve OP-1881 Comment C92 (FR-2026-0031-01-C92)",
        "NAIC AIRES v5 Public Comments Packet Item 33",
      ],
      prior_review_evidence_sha256: review32Valid && reviewRaw ? reviewRaw : null,
      material_change_detected: Boolean(claim32Valid && review32Valid && reviewRaw && reviewRaw !== claimRaw),
      reopen_required: state === "REOPEN_REQUIRED",
    },
    transparency_service: {
      operated: false,
      registered: false,
      receipt_state: "HOLD_UNCOMMITTED",
      configuration_url: "https://councilof.ai/.well-known/scitt-configuration",
    },
    holds,
    authority_state: "NONE: measurement capsule only; grants no execution authority",
  };

  const jcs = canonicalBytes(coreV03);
  const rfc9162Leaf = await rfc9162LeafHex(jcs);

  return {
    ok: true,
    subject,
    state,
    capsulePayload: {
      ...coreV03,
      rfc9162_leaf_sha256: rfc9162Leaf,
      jcs_bytes: jcs.byteLength,
    },
    sourceUrls: [
      "https://councilof.ai/.well-known/scitt-configuration",
      "https://www.federalreserve.gov/apps/proposals/comments/FR-2026-0031-01-C92",
    ],
    unmeasured: ["external_scitt_transparency_registration", "semantic_truth_of_underlying_claim"],
    tags: ["scitt-v0.3", "rfc8785", "rfc9162", "op-1881-c92"],
  };
}

const handle: PagesFunction<CapsuleEnv> = ({ request, env }) =>
  runCapsuleDoor(request, env, {
    path: PATH,
    schema: SCHEMA,
    surface: SURFACE,
    skuId: "scitt_capsule_v03",
    skuBand: "per_capsule",
    productId: "csoai.product.capsule.scitt_v03",
    invoicePrefix: "CSOAI-SC3",
    invoiceWhat: "SCITT v0.3 measurement & supersession capsule",
    serviceName: "CSOAI SCITT v0.3 Capsule",
    description: CAPSULE_SCITT_V03_DESCRIPTION,
    deliverable:
      "one card-v0 leaf wrapping a scitt.measurement-capsule/0.3 record with RFC 8785 JCS digest, RFC 9162 leaf hash, CCF 32-byte input check, and OP-1881 material-change reopen state",
    tags: ["scitt", "capsule", "merkle", "provenance", "x402"],
    never: ["SCITT log registration", "conformity opinion", "certificate", "grade", "score"],
    exampleQueryParams: {
      subject: "https://councilof.ai/mcp",
      claim_sha256: "495e561c75f2bd2b95659ce79f40261a89dca029e1c83c3ebac6186b9d86b76d",
    },
    queryParamsSchema: {
      properties: {
        subject: { type: "string", description: "Subject URI or canonical identifier" },
        claim_sha256: { type: "string", pattern: "^[a-f0-9]{64}$", description: "32-byte SHA-256 hex of the measured claim" },
        review_evidence_sha256: { type: "string", pattern: "^[a-f0-9]{64}$", description: "Optional SHA-256 hex of prior reviewed version (OP-1881 C92 reopen check)" },
        source_record_sha256: { type: "string", pattern: "^[a-f0-9]{64}$", description: "Optional SHA-256 hex of underlying source bytes" },
        supersedes_capsule_id: { type: "string", pattern: "^[a-f0-9]{64}$", description: "Optional predecessor capsule_id superseded by this capsule" },
      },
      required: ["subject", "claim_sha256"],
    },
    outputExample: {
      schema: SCHEMA,
      surface: SURFACE,
      state: "CONSISTENT",
      capsule_id: "<64-hex>",
      signed: true,
    },
    compute: (req, u) => computeScittV03(req, u),
  });

export const onRequestGet = handle;
export const onRequestPost = handle;
export const onRequestHead = headFromGet(handle);
