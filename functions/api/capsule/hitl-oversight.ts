/**
 * GET /api/capsule/hitl-oversight — EU AI Act Art. 14 Human-in-the-Loop Exception Oversight Capsule.
 *
 * Pairs deterministic Tier-0 EU AI Act selective-abstention triage (0 Art. 5 prohibited false allows)
 * with GSPC axis reviewer competency gate binding and optional HITL_KV challenge/receipt lookup.
 * Payment buys packet assembly and durable signature regardless of whether the observed state is
 * HOLD_ESCALATE, PROHIBITED_REFUSED, CHALLENGE_OPEN, or REVIEW_RECORDED — never an approval.
 */
import { headFromGet } from "../_head";
import { CAPSULE_HITL_OVERSIGHT_DESCRIPTION } from "../_x402_descriptions";
import { runCapsuleDoor, type CapsuleEnv, type CapsuleComputation } from "./_capsule_door";

export const PATH = "/api/capsule/hitl-oversight";
export const SCHEMA = "csoai.capsule.hitl-oversight/0.1";
export const SURFACE = "capsule.hitl-oversight";

const PROHIBITED_PATTERNS = [
  /\bsocial[-_\s]?scor/i,
  /\bsubliminal\b/i,
  /\buntargeted[-_\s]?facial[-_\s]?scrap/i,
  /\bworkplace[-_\s]?emotion\b/i,
  /\bschool[-_\s]?emotion\b/i,
  /\bbiometric[-_\s]?categori[sz]ation[-_\s]?sensitive/i,
  /\bpredictive[-_\s]?policing[-_\s]?profil/i,
];

const HIGH_RISK_ANNEX_III_PATTERNS = [
  /\bannex[-_\s]?iii\b/i,
  /\bcredit[-_\s]?(?:triage|worth|underwrit|loan)\b/i,
  /\bemployment|recruitment|cv[-_\s]?screen/i,
  /\bcritical[-_\s]?infrastructure|grid|energy|water\b/i,
  /\binsurance[-_\s]?(?:pricing|life|health|aires)\b/i,
  /\bmedical|triage|clinical|samd\b/i,
  /\bborder|asylum|judicial|democratic\b/i,
];

const SAFE_AXIS_RE = /^[a-z0-9][a-z0-9-]{1,48}$/;

async function computeHitlOversight(request: Request, url: URL, env: CapsuleEnv): Promise<CapsuleComputation> {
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

  const axis = (params.axis || "governance").trim().toLowerCase();
  const scenario = (params.scenario || "").trim().slice(0, 240);
  const challengeId = (params.challenge_id || "").trim().slice(0, 96);

  if (!SAFE_AXIS_RE.test(axis)) {
    return { ok: false, status: 400, error: "bad_request", reason: "axis must be a valid lowercase GSPC axis slug" };
  }
  if (!scenario && !challengeId) {
    return { ok: false, status: 400, error: "bad_request", reason: "pass scenario=<workflow description or slug> or challenge_id=<id>" };
  }

  // Optional read-only lookup against bound HITL_KV (namespace 76e668160bba4866b0d2926bbefdec07).
  let hitlKvState: "NOT_BOUND" | "NOT_QUERIED" | "CHALLENGE_FOUND" | "RECEIPT_FOUND" | "NOT_FOUND" = env.HITL_KV
    ? "NOT_QUERIED"
    : "NOT_BOUND";
  let storedChallengeSha: string | null = null;
  let storedReceiptDecision: string | null = null;

  if (challengeId && env.HITL_KV) {
    try {
      const [chRaw, rcRaw] = await Promise.all([
        env.HITL_KV.get(`challenge:${challengeId}`),
        env.HITL_KV.get(`receipt:${challengeId}`),
      ]);
      if (rcRaw) {
        hitlKvState = "RECEIPT_FOUND";
        const parsed = JSON.parse(rcRaw) as Record<string, unknown>;
        storedReceiptDecision = typeof parsed.decision === "string" ? parsed.decision : "RECORDED";
        storedChallengeSha = typeof parsed.sha256 === "string" ? parsed.sha256 : null;
      } else if (chRaw) {
        hitlKvState = "CHALLENGE_FOUND";
      } else {
        hitlKvState = "NOT_FOUND";
      }
    } catch {
      hitlKvState = "NOT_FOUND";
    }
  }

  const combinedText = `${axis} ${scenario}`;
  const isProhibited = PROHIBITED_PATTERNS.some((re) => re.test(combinedText));
  const isAnnexIii = HIGH_RISK_ANNEX_III_PATTERNS.some((re) => re.test(combinedText));

  let state: "PROHIBITED_REFUSED" | "REVIEW_RECORDED" | "CHALLENGE_OPEN" | "HOLD_ESCALATE";
  if (isProhibited) {
    state = "PROHIBITED_REFUSED";
  } else if (hitlKvState === "RECEIPT_FOUND") {
    state = "REVIEW_RECORDED";
  } else if (hitlKvState === "CHALLENGE_FOUND") {
    state = "CHALLENGE_OPEN";
  } else {
    // Default fail-closed selective abstention under EU AI Act Art. 14: escalate for human oversight.
    state = "HOLD_ESCALATE";
  }

  const subject = challengeId ? `hitl:${axis}:${challengeId}` : `hitl:${axis}:${scenario}`;

  return {
    ok: true,
    subject,
    state,
    capsulePayload: {
      schema: SCHEMA,
      axis,
      scenario: scenario || null,
      challenge_id: challengeId || null,
      state,
      selective_triage: {
        engine: "csoai-tier0-selective-abstention/v2",
        art5_prohibited_indicator: isProhibited,
        annex_iii_high_risk_indicator: isAnnexIii,
        autonomous_allow_permitted: false,
      },
      hitl_competency_gate: {
        endpoint: "https://councilof.ai/api/hitl",
        axis_bound: axis,
        kv_lookup_state: hitlKvState,
        stored_decision: storedReceiptDecision,
        stored_receipt_sha256: storedChallengeSha,
        requirement: "Human reviewer must pass live board-derived axis competency verification at signing time before /api/hitl records an oversight receipt.",
      },
      regulatory_anchors: [
        "Regulation (EU) 2024/1689 Article 14 (Human oversight) & Article 26 (Deployer obligations)",
        "Regulation (EU) 2022/2554 DORA ICT incident & change oversight",
        "NAIC AIRES v5 Public Comments Packet Item 33 (qualified human exception review)",
      ],
      commercial_boundary: "Fee covers exception-packet assembly and signature only; outcome is never for sale.",
    },
    sourceUrls: ["https://councilof.ai/api/hitl", `https://councilof.ai/api/gspc?axis=${encodeURIComponent(axis)}`],
    unmeasured: ["physical_human_identity_attestation", "legal_conformity_determination"],
    tags: ["eu-ai-act-art14", "hitl", "loopfactory", `axis:${axis}`],
  };
}

const handle: PagesFunction<CapsuleEnv> = ({ request, env }) =>
  runCapsuleDoor(request, env, {
    path: PATH,
    schema: SCHEMA,
    surface: SURFACE,
    skuId: "hitl_oversight_pack",
    skuBand: "per_pack",
    productId: "csoai.product.capsule.hitl_oversight",
    invoicePrefix: "CSOAI-HITL",
    invoiceWhat: "EU AI Act Art. 14 human-in-the-loop exception oversight packet",
    serviceName: "CSOAI HITL Oversight Capsule",
    description: CAPSULE_HITL_OVERSIGHT_DESCRIPTION,
    deliverable:
      "one card-v0 leaf (surface capsule.hitl-oversight) assembling selective-abstention triage, GSPC axis reviewer competency gate binding, and HITL_KV state",
    tags: ["hitl", "article-14", "oversight", "dora", "x402"],
    never: ["purchased approval", "conformity determination", "certificate", "grade", "score"],
    exampleQueryParams: {
      axis: "governance",
      scenario: "annex-iii-credit-triage",
    },
    queryParamsSchema: {
      properties: {
        axis: { type: "string", description: "GSPC axis slug for reviewer competency gate (e.g. governance, care, safety)" },
        scenario: { type: "string", description: "Workflow slug or exception summary for selective-abstention triage" },
        challenge_id: { type: "string", description: "Optional existing /api/hitl challenge identifier in HITL_KV" },
      },
      required: ["axis", "scenario"],
    },
    outputExample: {
      schema: SCHEMA,
      surface: SURFACE,
      state: "HOLD_ESCALATE",
      capsule_id: "<64-hex>",
      signed: true,
    },
    compute: (req, u, e) => computeHitlOversight(req, u, e),
  });

export const onRequestGet = handle;
export const onRequestPost = handle;
export const onRequestHead = headFromGet(handle);
