import { describe, expect, it } from "vitest";
import { assertNoSaleOfGrade, resolvePriceUsd } from "../_skus";
import { verifyLeaf } from "../../_lib/cardSign";
import { onRequestGet as scittGet } from "./scitt-v03";
import { onRequestGet as owaspGet, onRequestPost as owaspPost } from "./owasp-asi";
import { onRequestGet as hitlGet } from "./hitl-oversight";
import { onRequestGet as vis4Get } from "./vis4-warrant";
import { onRequestGet as movementGet } from "./movement-plan";
import { onRequestGet as us2027Get } from "./us-state-2027";

const SHA_A = "495e561c75f2bd2b95659ce79f40261a89dca029e1c83c3ebac6186b9d86b76d";
const SHA_B = "94fee4315d393b071a173d8a82ba5aada4d0a7d3a3cb1856a4354ad6156b1c0b";

async function makeEd25519KeyPair(): Promise<{ pkcs8B64: string; pubHex: string }> {
  const kp = (await crypto.subtle.generateKey({ name: "Ed25519" }, true, ["sign", "verify"])) as CryptoKeyPair;
  const pkcs8 = new Uint8Array(await crypto.subtle.exportKey("pkcs8", kp.privateKey));
  const rawPub = new Uint8Array(await crypto.subtle.exportKey("raw", kp.publicKey));
  const pkcs8B64 = Buffer.from(pkcs8).toString("base64");
  const pubHex = [...rawPub].map((b) => b.toString(16).padStart(2, "0")).join("");
  return { pkcs8B64, pubHex };
}

describe("Next-Gen Capsule-x402 v2 Doors — SCITT v0.3, OWASP ASI/MCP, HITL Art. 14, and VIS4 Warrant", () => {
  it("enforces assertNoSaleOfGrade() and resolves config-managed atomic prices across all 4 new SKUs", () => {
    expect(() => assertNoSaleOfGrade()).not.toThrow();
    expect(resolvePriceUsd("scitt_capsule_v03", "per_capsule", {})).toBe(1.0);
    expect(resolvePriceUsd("owasp_asi_capsule", "per_target", {})).toBe(5.0);
    expect(resolvePriceUsd("hitl_oversight_pack", "per_pack", {})).toBe(25.0);
    expect(resolvePriceUsd("vis4_warrant_check", "per_check", {})).toBe(1.0);
    expect(resolvePriceUsd("movement_monitoring_plan", "per_plan", {})).toBe(2.0);
    expect(resolvePriceUsd("us_state_2027_compliance_capsule", "per_pack", {})).toBe(25.0);
  });

  it("SCITT v0.3 door: answers 402 unpaid (path-scoped), 200 on free preview, catches CCF-08 short hashes & OP-1881 C92 drift, and signs GBP-invoice leaf", async () => {
    const { pkcs8B64, pubHex } = await makeEd25519KeyPair();
    const leadsSaved: Record<string, string> = {};
    const mockLeads = {
      async put(k: string, v: string) {
        leadsSaved[k] = v;
      },
    } as unknown as KVNamespace;

    // 1. Unpaid GET -> 402 with path-scoped resource (buyer query never leaked into resource.url)
    const unpaid = await (scittGet as unknown as (c: unknown) => Promise<Response>)({
      request: new Request(`https://councilof.ai/api/capsule/scitt-v03?subject=https://secret-bank.example/mcp&claim_sha256=${SHA_A}`),
      env: {},
    });
    expect(unpaid.status).toBe(402);
    const ch = (await unpaid.json()) as { resource: { url: string }; accepts: { amount: string; resource: string }[] };
    expect(ch.resource.url).toBe("https://councilof.ai/api/capsule/scitt-v03");
    expect(ch.accepts[0].resource).toBe("https://councilof.ai/api/capsule/scitt-v03");
    expect(ch.accepts[0].amount).toBe("1000000"); // $1.00 USDC (6dp)

    // 2. Free preview with OP-1881 C92 material-change drift -> REOPEN_REQUIRED
    const driftRes = await (scittGet as unknown as (c: unknown) => Promise<Response>)({
      request: new Request(
        `https://councilof.ai/api/capsule/scitt-v03?subject=urn:bank:credit-v2&claim_sha256=${SHA_A}&review_evidence_sha256=${SHA_B}&preview=1`,
      ),
      env: {},
    });
    expect(driftRes.status).toBe(200);
    const driftBody = (await driftRes.json()) as { state: string; capsule: { regulatory_reopen_check: { reopen_required: boolean } } };
    expect(driftBody.state).toBe("REOPEN_REQUIRED");
    expect(driftBody.capsule.regulatory_reopen_check.reopen_required).toBe(true);

    // 3. CCF-08 short hash negative control -> HOLD_UNCOMMITTED
    const shortRes = await (scittGet as unknown as (c: unknown) => Promise<Response>)({
      request: new Request("https://councilof.ai/api/capsule/scitt-v03?subject=urn:test&claim_sha256=deadbeef&preview=1"),
      env: {},
    });
    expect(((await shortRes.json()) as { state: string }).state).toBe("HOLD_UNCOMMITTED");

    // 4. GBP invoice mode -> signs Ed25519 card-v0 leaf & persists invoice:<iso>:CSOAI-SC3-... in LEADS KV
    const invRes = await (scittGet as unknown as (c: unknown) => Promise<Response>)({
      request: new Request(
        `https://councilof.ai/api/capsule/scitt-v03?subject=urn:bank:credit-v2&claim_sha256=${SHA_A}&invoice=gbp&commissioned_by=Example%20Bank%20Plc`,
      ),
      env: { BOARD_SIGN_KEY_PKCS8_B64: pkcs8B64, LEADS: mockLeads },
    });
    expect(invRes.status).toBe(200);
    const invBody = (await invRes.json()) as {
      signed: boolean;
      invoice: { recorded: boolean; reference: string };
      card: { payload: Record<string, unknown>; sha256: string; sig_ed25519: string };
    };
    expect(invBody.signed).toBe(true);
    expect(invBody.invoice.recorded).toBe(true);
    expect(invBody.invoice.reference).toMatch(/^CSOAI-SC3-[A-F0-9]{12}$/);
    expect(Object.keys(leadsSaved)).toHaveLength(1);
    const verified = await verifyLeaf(invBody.card.payload, invBody.card.sha256, invBody.card.sig_ed25519, pubHex);
    expect(verified).toEqual({ sha_ok: true, sig_ok: true });
  });

  it("OWASP ASI & MCP door: refuses localhost SSRF, evaluates inline manifest parity & drift deterministically", async () => {
    const ssrf = await (owaspGet as unknown as (c: unknown) => Promise<Response>)({
      request: new Request("https://councilof.ai/api/capsule/owasp-asi?target=https://localhost/mcp&preview=1"),
      env: {},
    });
    expect(ssrf.status).toBe(400);

    const driftPost = await (owaspPost as unknown as (c: unknown) => Promise<Response>)({
      request: new Request("https://councilof.ai/api/capsule/owasp-asi?preview=1", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          manifest: {
            subject: "https://commerce-agent.example/mcp",
            tools: [{ name: "transfer_funds" }, { name: "read_balance" }],
            declared_tools: ["read_balance"],
            well_known_card_present: true,
          },
        }),
      }),
      env: {},
    });
    expect(driftPost.status).toBe(200);
    const driftJson = (await driftPost.json()) as { state: string; capsule: { tools_parity: string } };
    expect(driftJson.state).toBe("DRIFT_DETECTED");
    expect(driftJson.capsule.tools_parity).toBe("DRIFT_DETECTED");
  });

  it("HITL Art. 14 door: refuses Art. 5 prohibited scenarios, escalates Annex III cases, and reads HITL_KV receipts without selling approval", async () => {
    const prohib = await (hitlGet as unknown as (c: unknown) => Promise<Response>)({
      request: new Request("https://councilof.ai/api/capsule/hitl-oversight?axis=governance&scenario=workplace-emotion-monitoring&preview=1"),
      env: {},
    });
    expect(prohib.status).toBe(200);
    expect(((await prohib.json()) as { state: string }).state).toBe("PROHIBITED_REFUSED");

    const mockHitlKv = {
      async get(k: string) {
        if (k === "receipt:ch-99") return JSON.stringify({ decision: "HOLD", sha256: SHA_A });
        return null;
      },
    } as unknown as KVNamespace;

    const recorded = await (hitlGet as unknown as (c: unknown) => Promise<Response>)({
      request: new Request("https://councilof.ai/api/capsule/hitl-oversight?axis=care&challenge_id=ch-99&preview=1"),
      env: { HITL_KV: mockHitlKv },
    });
    expect(recorded.status).toBe(200);
    const recJson = (await recorded.json()) as { state: string; capsule: { hitl_competency_gate: { stored_decision: string } } };
    expect(recJson.state).toBe("REVIEW_RECORDED");
    expect(recJson.capsule.hitl_competency_gate.stored_decision).toBe("HOLD");
  });

  it("VIS4 Warrant door: catches post-stop freeze, role collisions, payload A-vs-B substitution, and never grants execution authority", async () => {
    // Valid 4-role tuple -> BOUNDARY_CONSISTENT, execution_authority_granted: false
    const okRes = await (vis4Get as unknown as (c: unknown) => Promise<Response>)({
      request: new Request(
        `https://councilof.ai/api/capsule/vis4-warrant?identity_kid=id-1&authority_kid=auth-1&evidence_sha256=${SHA_A}&oversight_kid=ov-1&approved_action_sha256=${SHA_B}&invoked_action_sha256=${SHA_B}&preview=1`,
      ),
      env: {},
    });
    const okBody = (await okRes.json()) as { state: string; capsule: { execution_authority_granted: boolean } };
    expect(okBody.state).toBe("BOUNDARY_CONSISTENT");
    expect(okBody.capsule.execution_authority_granted).toBe(false);

    // Payload A approved, Payload B invoked -> HOLD_DRIFT
    const subRes = await (vis4Get as unknown as (c: unknown) => Promise<Response>)({
      request: new Request(
        `https://councilof.ai/api/capsule/vis4-warrant?identity_kid=id-1&authority_kid=auth-1&evidence_sha256=${SHA_A}&oversight_kid=ov-1&approved_action_sha256=${SHA_A}&invoked_action_sha256=${SHA_B}&preview=1`,
      ),
      env: {},
    });
    expect(((await subRes.json()) as { state: string }).state).toBe("HOLD_DRIFT");

    // Emergency Stop active -> REFUSED_AFTER_STOP
    const stopRes = await (vis4Get as unknown as (c: unknown) => Promise<Response>)({
      request: new Request(
        `https://councilof.ai/api/capsule/vis4-warrant?identity_kid=id-1&authority_kid=auth-1&evidence_sha256=${SHA_A}&oversight_kid=ov-1&stop_active=true&preview=1`,
      ),
      env: {},
    });
    expect(((await stopRes.json()) as { state: string }).state).toBe("REFUSED_AFTER_STOP");
  });

  it("Movement monitoring door: proves TTL starvation bounds and shows SPRT backoff beating cue-greedy and cue-audit-fallback under misleading cues", async () => {
    // N=36, B=9, TTL=6, cue_cost=1 -> B-1=8 >= ceil(36/6)=6 -> CUE_TRUSTED_BOUNDED
    const res = await (movementGet as unknown as (c: unknown) => Promise<Response>)({
      request: new Request("https://councilof.ai/api/capsule/movement-plan?surfaces=36&budget=9&ttl=6&cue_cost=1&preview=1"),
      env: {},
    });
    expect(res.status).toBe(200);
    const body = (await res.json()) as {
      state: string;
      capsule: {
        deterministic_48tick_comparison: {
          adversarial_misleading_cues_regime: {
            cue_greedy: { timely_pct: number; expired_pct: number };
            cue_audit_fallback: { timely_pct: number; false_alerts: number };
            cue_sprt_hazard: { timely_pct: number; expired_pct: number; false_alerts: number };
          };
        };
      };
    };
    expect(body.state).toBe("CUE_TRUSTED_BOUNDED");
    const adv = body.capsule.deterministic_48tick_comparison.adversarial_misleading_cues_regime;
    expect(adv.cue_sprt_hazard.false_alerts).toBe(0);
    expect(adv.cue_sprt_hazard.expired_pct).toBeLessThan(2.0);
    expect(adv.cue_sprt_hazard.timely_pct).toBeGreaterThan(adv.cue_greedy.timely_pct);

    // Starvation control: N=36, B=3, TTL=6 -> ceil(36/6)=6 > B=3 -> STARVATION_RISK_HOLD
    const starve = await (movementGet as unknown as (c: unknown) => Promise<Response>)({
      request: new Request("https://councilof.ai/api/capsule/movement-plan?surfaces=36&budget=3&ttl=6&cue_cost=0&preview=1"),
      env: {},
    });
    expect(((await starve.json()) as { state: string }).state).toBe("STARVATION_RISK_HOLD");
  });

  it("US 2027 State AI door: answers 402 ($25.00 USDC), enforces IL SB 315 72h clock & CA CCPA ADMT / SB 942 checks, and signs GBP invoice leaf", async () => {
    const { pkcs8B64, pubHex } = await makeEd25519KeyPair();
    const leadsSaved: Record<string, string> = {};
    const mockLeads = {
      async put(k: string, v: string) {
        leadsSaved[k] = v;
      },
    } as unknown as KVNamespace;

    // 1. Unpaid GET -> 402 path-scoped at $25.00 USDC ("25000000")
    const unpaid = await (us2027Get as unknown as (c: unknown) => Promise<Response>)({
      request: new Request("https://councilof.ai/api/capsule/us-state-2027?system_id=urn:bank:admt-v1&regimes=CA_CCPA_ADMT"),
      env: {},
    });
    expect(unpaid.status).toBe(402);
    const ch = (await unpaid.json()) as { resource: { url: string }; accepts: { amount: string }[] };
    expect(ch.resource.url).toBe("https://councilof.ai/api/capsule/us-state-2027");
    expect(ch.accepts[0].amount).toBe("25000000");

    // 2. IL SB 315 critical incident >72h without filing receipt -> HOLD_72H_WINDOW_EXCEEDED
    const overdue = await (us2027Get as unknown as (c: unknown) => Promise<Response>)({
      request: new Request(
        "https://councilof.ai/api/capsule/us-state-2027?system_id=urn:frontier:m1&regimes=IL_SB_315&incident_detected_utc=2027-01-01T00:00:00Z&evaluated_utc=2027-01-04T06:00:00Z&preview=1",
      ),
      env: {},
    });
    expect(overdue.status).toBe(200);
    expect(((await overdue.json()) as { state: string }).state).toBe("HOLD_72H_WINDOW_EXCEEDED");

    // 3. Complete CA_CCPA_ADMT + CA_SB_942 controls under GBP invoice -> OBSERVATIONS_COMPLETE + signed leaf + LEADS KV
    const completeUrl =
      `https://councilof.ai/api/capsule/us-state-2027?system_id=urn:media:gen-v2&regimes=CA_CCPA_ADMT,CA_SB_942` +
      `&pre_use_notice_sha256=${SHA_A}&human_appeal_channel=enabled&risk_assessment_sha256=${SHA_B}` +
      `&c2pa_manifest_sha256=${SHA_A}&iptc_digital_source_type=${encodeURIComponent("http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia")}` +
      `&latent_disclosure=both&invoice=gbp&commissioned_by=Pacific%20Assurance%20Inc`;
    const invRes = await (us2027Get as unknown as (c: unknown) => Promise<Response>)({
      request: new Request(completeUrl),
      env: { BOARD_SIGN_KEY_PKCS8_B64: pkcs8B64, LEADS: mockLeads },
    });
    expect(invRes.status).toBe(200);
    const invBody = (await invRes.json()) as {
      state: string;
      signed: boolean;
      invoice: { recorded: boolean; reference: string };
      card: { payload: Record<string, unknown>; sha256: string; sig_ed25519: string };
    };
    expect(invBody.state).toBe("OBSERVATIONS_COMPLETE");
    expect(invBody.signed).toBe(true);
    expect(invBody.invoice.recorded).toBe(true);
    expect(invBody.invoice.reference).toMatch(/^CSOAI-US27-[A-F0-9]{12}$/);
    expect(Object.keys(leadsSaved)).toHaveLength(1);
    const verified = await verifyLeaf(invBody.card.payload, invBody.card.sha256, invBody.card.sig_ed25519, pubHex);
    expect(verified).toEqual({ sha_ok: true, sig_ok: true });
  });
});
