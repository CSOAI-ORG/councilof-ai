/**
 * GET /api/capsule/owasp-asi — OWASP ASI Top 10 (2026) & OWASP MCP Top 10 security surface capsule.
 *
 * Performs deterministic read-only surface observations on a public https MCP/agent endpoint
 * (?target=<https-url>) or a posted JSON manifest (POST {"manifest": {...}}), never calling tools/call.
 * Checks discovery parity, RFC 8785 tool-schema digest (ASI02/MCP02/MCP03), four-role separation
 * markers (ASI03/MCP07), .well-known supply-chain metadata (ASI04), acyclic lineage / stop-freeze
 * declarations (ASI06), upstream dependency freshness (ASI08), and HITL oversight linkage (ASI09).
 */
import { headFromGet } from "../_head";
import { CAPSULE_OWASP_ASI_DESCRIPTION } from "../_x402_descriptions";
import { canonicalBytes, sha256Hex } from "../../_lib/cardSign";
import {
  runCapsuleDoor,
  checkPublicHttpsUrl,
  type CapsuleEnv,
  type CapsuleComputation,
} from "./_capsule_door";

export const PATH = "/api/capsule/owasp-asi";
export const SCHEMA = "csoai.capsule.owasp-asi/0.1";
export const SURFACE = "capsule.owasp-asi";
const READ_TIMEOUT_MS = 8_000;
const MAX_READ_BYTES = 512 * 1024;

type ManifestInput = {
  subject: string;
  tools: { name: string; description?: string; inputSchema?: unknown }[];
  declaredToolNames: string[] | null;
  protocolVersion: string | null;
  declaredProtocolVersion: string | null;
  hasFourRoleSeparation: boolean;
  hasAcyclicProvenance: boolean;
  hasPostStopFreeze: boolean;
  hasDependencyFreshnessPin: boolean;
  hasHitlOversightLink: boolean;
  wellKnownCardPresent: boolean;
  sourceUrls: string[];
};

async function fetchJsonBounded(url: string, init: RequestInit): Promise<{ ok: boolean; status: number | null; json: Record<string, unknown> | null }> {
  try {
    const r = await fetch(url, { ...init, redirect: "manual", signal: AbortSignal.timeout(READ_TIMEOUT_MS) });
    const buf = new Uint8Array(await r.arrayBuffer());
    if (buf.byteLength > MAX_READ_BYTES) return { ok: false, status: r.status, json: null };
    const txt = new TextDecoder().decode(buf);
    const ct = r.headers.get("content-type") || "";
    if (ct.includes("text/event-stream")) {
      const frames = txt
        .replace(/\r\n/g, "\n")
        .split(/\n\n/)
        .map((ev) => ev.split("\n").filter((l) => l.startsWith("data:")).map((l) => l.slice(5).trim()).join("\n"))
        .filter(Boolean);
      return { ok: r.ok, status: r.status, json: frames.length ? (JSON.parse(frames[frames.length - 1]) as Record<string, unknown>) : null };
    }
    return { ok: r.ok, status: r.status, json: JSON.parse(txt) as Record<string, unknown> };
  } catch {
    return { ok: false, status: null, json: null };
  }
}

async function readLiveTarget(targetUrl: string): Promise<{ ok: true; data: ManifestInput } | { ok: false; uncheckableReason: string }> {
  const origin = new URL(targetUrl).origin;
  const cardUrl = `${origin}/.well-known/mcp/server-card.json`;
  const headers = {
    "content-type": "application/json",
    accept: "application/json, text/event-stream",
    "user-agent": "csoai-owasp-asi-capsule/0.1 (+https://councilof.ai/api/x402)",
  };
  const [cardRes, initRes] = await Promise.all([
    fetchJsonBounded(cardUrl, { headers: { accept: "application/json" } }),
    fetchJsonBounded(targetUrl, {
      method: "POST",
      headers,
      body: JSON.stringify({
        jsonrpc: "2.0",
        id: 1,
        method: "initialize",
        params: { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "csoai-owasp-asi", version: "0.1" } },
      }),
    }),
  ]);

  const initResult = (initRes.json?.result as Record<string, unknown> | undefined) ?? null;
  if (!initResult && !cardRes.json) {
    return { ok: false, uncheckableReason: `LIVE_DISCOVERY_UNREACHABLE (HTTP ${initRes.status ?? "ERR"})` };
  }

  let tools: { name: string; description?: string; inputSchema?: unknown }[] = [];
  if (initResult) {
    const listRes = await fetchJsonBounded(targetUrl, {
      method: "POST",
      headers,
      body: JSON.stringify({ jsonrpc: "2.0", id: 2, method: "tools/list", params: {} }),
    });
    const rawTools = ((listRes.json?.result as Record<string, unknown> | undefined)?.tools as unknown[]) ?? [];
    tools = rawTools
      .filter((t): t is Record<string, unknown> => Boolean(t && typeof t === "object" && typeof (t as Record<string, unknown>).name === "string"))
      .map((t) => ({ name: String(t.name), description: typeof t.description === "string" ? t.description : undefined, inputSchema: t.inputSchema }));
  }

  const cardToolsRaw = (cardRes.json?.tools as unknown[] | undefined) ?? null;
  const declaredToolNames = Array.isArray(cardToolsRaw)
    ? cardToolsRaw
        .map((t) => (typeof t === "string" ? t : t && typeof t === "object" && typeof (t as Record<string, unknown>).name === "string" ? String((t as Record<string, unknown>).name) : null))
        .filter((x): x is string => Boolean(x))
        .sort()
    : null;
  const cardJsonText = JSON.stringify(cardRes.json ?? {});

  return {
    ok: true,
    data: {
      subject: targetUrl,
      tools,
      declaredToolNames,
      protocolVersion: typeof initResult?.protocolVersion === "string" ? initResult.protocolVersion : null,
      declaredProtocolVersion: typeof cardRes.json?.protocolVersion === "string" ? String(cardRes.json.protocolVersion) : null,
      hasFourRoleSeparation: /vis4|authority_state|four-role/i.test(cardJsonText),
      hasAcyclicProvenance: /prov|merkle|capsule/i.test(cardJsonText),
      hasPostStopFreeze: /stop|freeze|hold/i.test(cardJsonText),
      hasDependencyFreshnessPin: /sha256|as_of|digest/i.test(cardJsonText),
      hasHitlOversightLink: /hitl|human|oversight/i.test(cardJsonText),
      wellKnownCardPresent: Boolean(cardRes.ok && cardRes.json),
      sourceUrls: [targetUrl, ...(cardRes.ok ? [cardUrl] : [])],
    },
  };
}

async function computeOwaspAsi(request: Request, url: URL): Promise<CapsuleComputation> {
  let manifestData: ManifestInput | null = null;
  let targetParam = (url.searchParams.get("target") || "").trim();

  if (request.method === "POST") {
    const ct = (request.headers.get("content-type") || "").toLowerCase();
    if (ct.includes("application/json")) {
      let body: Record<string, unknown>;
      try {
        body = (await request.json()) as Record<string, unknown>;
      } catch {
        return { ok: false, status: 400, error: "bad_request", reason: "POST body must be valid JSON" };
      }
      if (typeof body.target === "string") targetParam = body.target.trim();
      if (body.manifest && typeof body.manifest === "object") {
        const m = body.manifest as Record<string, unknown>;
        const rawTools = Array.isArray(m.tools) ? m.tools : [];
        const tools = rawTools
          .filter((t): t is Record<string, unknown> => Boolean(t && typeof t === "object" && typeof (t as Record<string, unknown>).name === "string"))
          .map((t) => ({ name: String(t.name), description: typeof t.description === "string" ? t.description : undefined, inputSchema: t.inputSchema }));
        const decl = Array.isArray(m.declared_tools) ? m.declared_tools.filter((x): x is string => typeof x === "string").sort() : null;
        manifestData = {
          subject: typeof m.subject === "string" && m.subject.trim() ? m.subject.trim().slice(0, 200) : "manifest:inline",
          tools,
          declaredToolNames: decl,
          protocolVersion: typeof m.protocol_version === "string" ? m.protocol_version : "2025-06-18",
          declaredProtocolVersion: typeof m.declared_protocol_version === "string" ? m.declared_protocol_version : null,
          hasFourRoleSeparation: Boolean(m.four_role_separation),
          hasAcyclicProvenance: Boolean(m.acyclic_provenance),
          hasPostStopFreeze: Boolean(m.post_stop_freeze),
          hasDependencyFreshnessPin: Boolean(m.dependency_freshness_pin),
          hasHitlOversightLink: Boolean(m.hitl_oversight_link),
          wellKnownCardPresent: Boolean(m.well_known_card_present),
          sourceUrls: [],
        };
      }
    }
  }

  if (!manifestData) {
    if (!targetParam) {
      return { ok: false, status: 400, error: "bad_request", reason: "pass target=<public https MCP/agent URL> or POST {\"manifest\": {...}}" };
    }
    const checked = checkPublicHttpsUrl(targetParam);
    if (!checked.ok) {
      return { ok: false, status: 400, error: "url_refused", reason: checked.reason };
    }
    const live = await readLiveTarget(checked.url.toString());
    if (!live.ok) {
      return {
        ok: true,
        uncheckable: true,
        uncheckableReason: live.uncheckableReason,
        subject: checked.url.toString(),
        state: "UNCHECKABLE",
        capsulePayload: {
          schema: SCHEMA,
          subject: checked.url.toString(),
          state: "UNCHECKABLE",
          reason: live.uncheckableReason,
          tool_called: false,
        },
        sourceUrls: [checked.url.toString()],
        unmeasured: ["runtime_tool_execution", "internal_prompt_injection_resistance"],
      };
    }
    manifestData = live.data;
  }

  const sortedLiveNames = [...new Set(manifestData.tools.map((t) => t.name))].sort();
  const toolSchemaJcsDigest = await sha256Hex(
    canonicalBytes(manifestData.tools.map((t) => ({ name: t.name, inputSchema: t.inputSchema ?? null })).sort((a, b) => a.name.localeCompare(b.name))),
  );
  const toolsParity =
    manifestData.declaredToolNames === null
      ? "SINGLE_SURFACE_ONLY"
      : JSON.stringify(manifestData.declaredToolNames) === JSON.stringify(sortedLiveNames)
        ? "PARITY_MATCH"
        : "DRIFT_DETECTED";
  const protocolParity =
    !manifestData.declaredProtocolVersion || !manifestData.protocolVersion
      ? "SINGLE_SURFACE_ONLY"
      : manifestData.declaredProtocolVersion === manifestData.protocolVersion
        ? "PARITY_MATCH"
        : "DRIFT_DETECTED";

  const driftDetected = toolsParity === "DRIFT_DETECTED" || protocolParity === "DRIFT_DETECTED";

  const asiObservations = {
    ASI01_goal_hijack: "UNMEASURED_AT_DISCOVERY_BOUNDARY",
    ASI02_tool_misuse_and_schema_pin: sortedLiveNames.length > 0 ? `PINNED_${sortedLiveNames.length}_TOOLS` : "NO_TOOLS_LISTED",
    ASI03_identity_and_privilege_separation: manifestData.hasFourRoleSeparation ? "DECLARED_SEPARATE" : "NOT_DECLARED_ON_SURFACE",
    ASI04_supply_chain_discovery_parity: driftDetected ? "DRIFT_DETECTED" : manifestData.wellKnownCardPresent ? "CARD_PRESENT" : "NO_WELL_KNOWN_CARD",
    ASI05_unexpected_code_execution: "UNMEASURED_NO_TOOL_INVOKED",
    ASI06_memory_poisoning_and_stop_freeze:
      manifestData.hasAcyclicProvenance && manifestData.hasPostStopFreeze ? "DECLARED_PROV_AND_FREEZE" : "PARTIAL_OR_UNDECLARED",
    ASI07_inter_agent_message_integrity: protocolParity,
    ASI08_cascading_failure_dependency_pin: manifestData.hasDependencyFreshnessPin ? "DIGEST_PIN_OBSERVED" : "NO_DIGEST_PIN_OBSERVED",
    ASI09_human_agent_trust_hitl_link: manifestData.hasHitlOversightLink ? "HITL_SURFACE_LINKED" : "NO_HITL_LINK_OBSERVED",
    ASI10_rogue_agent_containment: manifestData.hasPostStopFreeze ? "STOP_SURFACE_DECLARED" : "UNMEASURED_AT_DISCOVERY",
  };

  const state = driftDetected
    ? "DRIFT_DETECTED"
    : manifestData.wellKnownCardPresent && sortedLiveNames.length > 0
      ? "OBSERVED_DETERMINISTIC"
      : "PARTIAL_SURFACE";

  return {
    ok: true,
    subject: manifestData.subject,
    state,
    capsulePayload: {
      schema: SCHEMA,
      subject: manifestData.subject,
      state,
      tool_count: sortedLiveNames.length,
      tool_schema_rfc8785_sha256: toolSchemaJcsDigest,
      tools_parity: toolsParity,
      protocol_negotiated: manifestData.protocolVersion,
      owasp_asi_2026: asiObservations,
      tool_called: false,
      scope: "Deterministic discovery and manifest observations only; never executes tools/call and never certifies absence of vulnerabilities.",
    },
    detail: {
      tool_names: sortedLiveNames.slice(0, 100),
      declared_tool_names: manifestData.declaredToolNames,
    },
    sourceUrls: manifestData.sourceUrls,
    unmeasured: [
      "ASI01_runtime_prompt_injection",
      "ASI05_sandbox_escape_under_execution",
      "tools_call_behaviour",
    ],
    tags: ["owasp-asi-2026", "owasp-mcp-top10", "asisecurity"],
  };
}

const handle: PagesFunction<CapsuleEnv> = ({ request, env }) =>
  runCapsuleDoor(request, env, {
    path: PATH,
    schema: SCHEMA,
    surface: SURFACE,
    skuId: "owasp_asi_capsule",
    skuBand: "per_target",
    productId: "csoai.product.capsule.owasp_asi",
    invoicePrefix: "CSOAI-ASI",
    invoiceWhat: "OWASP ASI Top 10 & MCP Top 10 deterministic surface evidence capsule",
    serviceName: "CSOAI OWASP ASI & MCP Capsule",
    description: CAPSULE_OWASP_ASI_DESCRIPTION,
    deliverable:
      "one card-v0 leaf (surface capsule.owasp-asi) with RFC 8785 tool-schema digest and deterministic ASI01-ASI10 surface observations",
    tags: ["owasp", "asi", "mcp", "security-evidence", "x402"],
    never: ["tool invocation", "penetration-test pass", "security certificate", "grade", "score"],
    exampleQueryParams: {
      target: "https://councilof.ai/mcp",
    },
    queryParamsSchema: {
      properties: {
        target: { type: "string", format: "uri", pattern: "^https://", description: "Public https MCP or agent discovery URL" },
      },
      required: ["target"],
    },
    outputExample: {
      schema: SCHEMA,
      surface: SURFACE,
      state: "OBSERVED_DETERMINISTIC",
      capsule_id: "<64-hex>",
      signed: true,
    },
    compute: (req, u) => computeOwaspAsi(req, u),
  });

export const onRequestGet = handle;
export const onRequestPost = handle;
export const onRequestHead = headFromGet(handle);
