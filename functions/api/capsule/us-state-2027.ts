/**
 * GET /api/capsule/us-state-2027 — US Enacted 2027 State AI Transparency, ADMT & Incident Capsule.
 *
 * Assembles deterministic technical observations across five US state statutory AI regimes
 * in force from 1 January 2027:
 *   1. CA_CCPA_ADMT  — California CCPA Automated Decisionmaking Technology regulations
 *                      (pre-use notice digest, human appeal channel, risk-assessment digest);
 *   2. CA_SB_942     — California AI Transparency Act (C2PA manifest digest, IPTC
 *                      digitalSourceType token, latent provenance disclosure method);
 *   3. CO_SB_26_189  — Colorado AI Act consequential-decision artefact digests
 *                      (impact assessment digest, adverse explanation flag, bias audit digest);
 *   4. NY_RAISE      — New York RAISE Act frontier safety protocol & third-party audit digests;
 *   5. IL_SB_315     — Illinois critical-incident 72-hour notification clock check
 *                      (deterministic elapsed-hour delta between incident_detected_utc and
 *                      evaluated_utc, checking whether a 64-hex filing receipt digest exists
 *                      before the 72-hour boundary).
 *
 * Strictly measurement and artefact-presence verification — never legal advice, never a
 * statutory determination, and never a grade or certificate.
 */
import { headFromGet } from "../_head";
import { CAPSULE_US_STATE_2027_DESCRIPTION } from "../_x402_descriptions";
import { runCapsuleDoor, type CapsuleEnv, type CapsuleComputation } from "./_capsule_door";

export const PATH = "/api/capsule/us-state-2027";
export const SCHEMA = "csoai.capsule.us-state-2027/0.1";
export const SURFACE = "capsule.us-state-2027";

const HEX64_RE = /^[a-f0-9]{64}$/i;
const VALID_REGIMES = ["CA_CCPA_ADMT", "CA_SB_942", "CO_SB_26_189", "NY_RAISE", "IL_SB_315"] as const;
type RegimeId = (typeof VALID_REGIMES)[number];

function isHex64(v: string | undefined): boolean {
  return Boolean(v && HEX64_RE.test(v.trim()));
}

async function computeUsState2027(request: Request, url: URL): Promise<CapsuleComputation> {
  const params: Record<string, string> = Object.fromEntries(url.searchParams.entries());
  if (request.method === "POST") {
    const ct = (request.headers.get("content-type") || "").toLowerCase();
    if (ct.includes("application/json")) {
      try {
        const body = (await request.json()) as Record<string, unknown>;
        for (const [k, v] of Object.entries(body)) {
          if (typeof v === "string" || typeof v === "number" || typeof v === "boolean") {
            params[k] = String(v);
          }
        }
      } catch {
        return { ok: false, status: 400, error: "bad_request", reason: "POST body must be valid JSON" };
      }
    }
  }

  const systemId = (params.system_id || "").trim();
  if (!systemId || systemId.length > 128 || /\s/.test(systemId)) {
    return {
      ok: false,
      status: 400,
      error: "bad_request",
      reason: "system_id is required (1..128 non-whitespace URI or identifier characters)",
    };
  }

  const rawRegimes = (params.regimes || "CA_CCPA_ADMT,CA_SB_942")
    .split(",")
    .map((s) => s.trim().toUpperCase())
    .filter(Boolean);

  if (rawRegimes.length === 0) {
    return { ok: false, status: 400, error: "bad_request", reason: "regimes must name at least one 2027 regime or NONE" };
  }

  if (rawRegimes.length === 1 && rawRegimes[0] === "NONE") {
    return {
      ok: true,
      subject: `us2027:${systemId}:OUT_OF_SCOPE`,
      state: "OUT_OF_SCOPE_DECLARED",
      capsulePayload: {
        schema: SCHEMA,
        system_id: systemId,
        state: "OUT_OF_SCOPE_DECLARED",
        regimes_evaluated: [],
        missing_controls: [],
        authority_state: "NONE: deployer out-of-scope declaration recorded without legal opinion",
      },
      sourceUrls: ["https://councilof.ai/api/gspc"],
      unmeasured: ["statutory_applicability_threshold", "legal_counsel_review"],
      tags: ["us-state-2027", "out-of-scope"],
    };
  }

  const unknown = rawRegimes.filter((r) => !(VALID_REGIMES as readonly string[]).includes(r));
  if (unknown.length > 0) {
    return {
      ok: false,
      status: 400,
      error: "bad_request",
      reason: `unknown regime(s): ${unknown.join(", ")}. Supported: ${VALID_REGIMES.join(", ")}, NONE`,
    };
  }

  const regimes = [...new Set(rawRegimes)] as RegimeId[];
  const observations: Record<string, Record<string, unknown>> = {};
  const missingControls: string[] = [];
  let il72hExceeded = false;

  for (const reg of regimes) {
    if (reg === "CA_CCPA_ADMT") {
      const preNoticeOk = isHex64(params.pre_use_notice_sha256);
      const appealOk = (params.human_appeal_channel || "").trim().toLowerCase() === "enabled";
      const riskOk = isHex64(params.risk_assessment_sha256);
      if (!preNoticeOk) missingControls.push("CA_CCPA_ADMT:pre_use_notice_sha256");
      if (!appealOk) missingControls.push("CA_CCPA_ADMT:human_appeal_channel=enabled");
      if (!riskOk) missingControls.push("CA_CCPA_ADMT:risk_assessment_sha256");
      observations.CA_CCPA_ADMT = {
        effective_date: "2027-01-01",
        pre_use_notice_digest_present: preNoticeOk,
        human_appeal_channel_enabled: appealOk,
        risk_assessment_digest_present: riskOk,
      };
    } else if (reg === "CA_SB_942") {
      const c2paOk = isHex64(params.c2pa_manifest_sha256);
      const iptcType = (params.iptc_digital_source_type || "").trim();
      const iptcOk = iptcType.startsWith("http://cv.iptc.org/newscodes/digitalsourcetype/");
      const latentOk = ["c2pa-hard-binding", "watermark-declared", "both"].includes(
        (params.latent_disclosure || "").trim().toLowerCase(),
      );
      if (!c2paOk) missingControls.push("CA_SB_942:c2pa_manifest_sha256");
      if (!iptcOk) missingControls.push("CA_SB_942:iptc_digital_source_type");
      if (!latentOk) missingControls.push("CA_SB_942:latent_disclosure");
      observations.CA_SB_942 = {
        effective_date: "2027-01-01",
        c2pa_manifest_digest_present: c2paOk,
        iptc_digital_source_type_valid: iptcOk,
        latent_disclosure_declared: latentOk,
      };
    } else if (reg === "CO_SB_26_189") {
      const impactOk = isHex64(params.impact_assessment_sha256);
      const explainOk = (params.adverse_explanation || "").trim().toLowerCase() === "enabled";
      const biasAuditOk = isHex64(params.bias_audit_sha256);
      if (!impactOk) missingControls.push("CO_SB_26_189:impact_assessment_sha256");
      if (!explainOk) missingControls.push("CO_SB_26_189:adverse_explanation=enabled");
      if (!biasAuditOk) missingControls.push("CO_SB_26_189:bias_audit_sha256");
      observations.CO_SB_26_189 = {
        effective_date: "2027-01-01",
        impact_assessment_digest_present: impactOk,
        adverse_decision_explanation_enabled: explainOk,
        algorithmic_discrimination_audit_digest_present: biasAuditOk,
      };
    } else if (reg === "NY_RAISE") {
      const protoOk = isHex64(params.safety_protocol_sha256);
      const auditOk = isHex64(params.third_party_audit_sha256);
      const redactOk = ["recorded", "none_redacted"].includes((params.redaction_basis || "").trim().toLowerCase());
      if (!protoOk) missingControls.push("NY_RAISE:safety_protocol_sha256");
      if (!auditOk) missingControls.push("NY_RAISE:third_party_audit_sha256");
      if (!redactOk) missingControls.push("NY_RAISE:redaction_basis");
      observations.NY_RAISE = {
        effective_date: "2027-01-01",
        frontier_safety_protocol_digest_present: protoOk,
        third_party_audit_digest_present: auditOk,
        redaction_basis_recorded: redactOk,
      };
    } else if (reg === "IL_SB_315") {
      const detectedMs = Date.parse(params.incident_detected_utc || "");
      const evalMs = Date.parse(params.evaluated_utc || "");
      if (!Number.isFinite(detectedMs) || !Number.isFinite(evalMs) || evalMs < detectedMs) {
        return {
          ok: false,
          status: 400,
          error: "bad_request",
          reason: "IL_SB_315 requires valid ISO-8601 incident_detected_utc and evaluated_utc (evaluated >= detected)",
        };
      }
      const elapsedHours = Math.round(((evalMs - detectedMs) / 3_600_000) * 100) / 100;
      const receiptOk = isHex64(params.incident_receipt_sha256);
      if (elapsedHours > 72 && !receiptOk) {
        il72hExceeded = true;
        missingControls.push("IL_SB_315:72h_incident_receipt_sha256_overdue");
      } else if (!receiptOk) {
        missingControls.push("IL_SB_315:incident_receipt_sha256_pending_within_72h");
      }
      observations.IL_SB_315 = {
        effective_date: "2027-01-01",
        elapsed_hours: elapsedHours,
        statutory_window_hours: 72,
        incident_receipt_digest_present: receiptOk,
        window_exceeded_without_receipt: elapsedHours > 72 && !receiptOk,
      };
    }
  }

  let state: "OBSERVATIONS_COMPLETE" | "HOLD_MISSING_CONTROLS" | "HOLD_72H_WINDOW_EXCEEDED";
  if (il72hExceeded) {
    state = "HOLD_72H_WINDOW_EXCEEDED";
  } else if (missingControls.length > 0) {
    state = "HOLD_MISSING_CONTROLS";
  } else {
    state = "OBSERVATIONS_COMPLETE";
  }

  const subject = `us2027:${systemId}:${regimes.join("+")}`;

  return {
    ok: true,
    subject,
    state,
    capsulePayload: {
      schema: SCHEMA,
      subject,
      system_id: systemId,
      state,
      regimes_evaluated: regimes,
      missing_controls_count: missingControls.length,
      missing_controls: missingControls,
      regime_observations: observations,
      authority_state: "NONE: technical artefact-digest and clock measurement only; never legal advice",
    },
    sourceUrls: ["https://councilof.ai/api/gspc", "https://councilof.ai/api/art50/marking-evidence"],
    unmeasured: [
      "substantive_adequacy_of_referenced_assessments",
      "revenue_or_compute_statutory_thresholds",
      "legal_sufficiency_determination",
    ],
    tags: ["us-state-2027", "ccpa-admt", "sb-942", "colorado-ai", "ny-raise", "il-sb-315"],
  };
}

const handle: PagesFunction<CapsuleEnv> = ({ request, env }) =>
  runCapsuleDoor(request, env, {
    path: PATH,
    schema: SCHEMA,
    surface: SURFACE,
    skuId: "us_state_2027_compliance_capsule",
    skuBand: "per_pack",
    productId: "csoai.product.capsule.us_state_2027",
    invoicePrefix: "CSOAI-US27",
    invoiceWhat: "US 2027 enacted state AI artefact-digest & 72h incident-clock observation capsule",
    serviceName: "CSOAI US 2027 State AI Observation Capsule",
    description: CAPSULE_US_STATE_2027_DESCRIPTION,
    deliverable:
      "one card-v0 leaf (surface capsule.us-state-2027) recording technical digest and 72-hour clock checks across CA CCPA ADMT, CA SB 942, CO SB 26-189, NY RAISE, and IL SB 315",
    tags: ["us-state-2027", "ccpa-admt", "sb-942", "ny-raise", "x402"],
    never: ["legal advice", "grade", "score", "statutory approval"],
    exampleQueryParams: {
      system_id: "urn:deployer:underwriting-v4",
      regimes: "CA_CCPA_ADMT,CA_SB_942",
    },
    queryParamsSchema: {
      properties: {
        system_id: { type: "string", description: "Target AI system URI or identifier (1..128 chars)" },
        regimes: {
          type: "string",
          description: "Comma-separated subset of CA_CCPA_ADMT, CA_SB_942, CO_SB_26_189, NY_RAISE, IL_SB_315, or NONE",
        },
        pre_use_notice_sha256: { type: "string", description: "Optional 64-hex SHA-256 of CCPA ADMT pre-use notice" },
        human_appeal_channel: { type: "string", description: "Optional 'enabled' flag for CCPA ADMT human appeal route" },
        risk_assessment_sha256: { type: "string", description: "Optional 64-hex SHA-256 of CCPA ADMT risk assessment" },
        c2pa_manifest_sha256: { type: "string", description: "Optional 64-hex SHA-256 of CA SB 942 C2PA manifest" },
        iptc_digital_source_type: { type: "string", description: "Optional IPTC digitalSourceType URI for CA SB 942" },
        latent_disclosure: { type: "string", description: "Optional 'c2pa-hard-binding', 'watermark-declared', or 'both'" },
        incident_detected_utc: { type: "string", description: "ISO-8601 detection timestamp when evaluating IL_SB_315" },
        evaluated_utc: { type: "string", description: "ISO-8601 evaluation timestamp when evaluating IL_SB_315" },
        incident_receipt_sha256: { type: "string", description: "Optional 64-hex SHA-256 of filed IL_SB_315 incident notice" },
      },
      required: ["system_id"],
    },
    outputExample: {
      schema: SCHEMA,
      surface: SURFACE,
      state: "OBSERVATIONS_COMPLETE",
      capsule_id: "<64-hex>",
      signed: true,
    },
    compute: (req, u) => computeUsState2027(req, u),
  });

export const onRequestGet = handle;
export const onRequestPost = handle;
export const onRequestHead = headFromGet(handle);
