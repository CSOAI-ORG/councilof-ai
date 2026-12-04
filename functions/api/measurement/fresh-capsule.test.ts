/**
 * The fresh-capsule x402 door. Listing = challenge is the first test: the entry in
 * /.well-known/x402.json and the door's own 402 are compared field by field, so a buyer who reads
 * the listing signs exactly what the door will accept.
 */
import { afterEach, describe, expect, it, vi } from "vitest";
import { onRequestGet, measure, PATH } from "./fresh-capsule";
import { onRequestGet as x402Json } from "../../.well-known/x402.json";
import { toLegacyNetwork } from "../_x402_config";
import * as payments from "../_x402";
import { canonicalBytes, sha256Hex, verifyLeaf } from "../../_lib/cardSign";
import frozen from "../../../public/interop/frozen-provision-hashes.json";
import { REPORT_PATH } from "../../_lib/frozenComparisonReceipt";
import { parseLexical, recomputeCapsuleId } from "../../_lib/measurementCapsule";

vi.setConfig({ testTimeout: 60_000 });
const ORIGIN = "https://councilof.ai";
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

type Any = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
const call = async (qs = "", headers: Record<string, string> = {}) => {
  const res = await onRequestGet({ request: new Request(`${ORIGIN}${PATH}${qs}`, { headers }), env: {} } as never);
  return { res, body: (await res.json()) as Any };
};

/** A fake MCP endpoint: its discovery documents and its initialize / tools/list answers. */
function fakeServer(opts: { card?: Any | null; tools: string[]; version?: string; protocol?: string }) {
  const seen: string[] = [];
  vi.stubGlobal("fetch", vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    seen.push(url);
    if (url.endsWith("/.well-known/mcp/server-card.json"))
      return opts.card ? Response.json(opts.card) : new Response("nope", { status: 404 });
    if (url.endsWith("/.well-known/mcp.json")) return new Response("nope", { status: 404 });
    if (url === "https://svc.example/mcp") {
      const body = JSON.parse(String(init?.body ?? "{}"));
      if (body.method === "initialize")
        return Response.json({ jsonrpc: "2.0", id: 1, result: { protocolVersion: opts.protocol ?? "2025-06-18", serverInfo: { name: "svc", version: opts.version ?? "1.2.3" }, capabilities: { tools: {} } } }, { headers: { "mcp-session-id": "s1" } });
      if (body.method === "tools/list")
        return new Response(`event: message\ndata: ${JSON.stringify({ jsonrpc: "2.0", id: 2, result: { tools: opts.tools.map((name) => ({ name, inputSchema: { type: "object" } })) } })}\n\n`, { headers: { "content-type": "text/event-stream" } });
      return new Response(null, { status: 202 });
    }
    throw new Error(`unexpected fetch ${url}`);
  }));
  return seen;
}

describe("listing = challenge", () => {
  it("the x402.json entry carries exactly the door's 402 accepts (accepts = v2 verbatim, accepts_v1 = the settle path's projection)", async () => {
    const { res, body } = await call();
    expect(res.status).toBe(402);
    const header = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(res.headers.get("PAYMENT-REQUIRED")!), (ch) => ch.charCodeAt(0))));
    // PAYMENT-REQUIRED header (ruling 3, amended 2026-09-27): the header accepts[] is the v2 payment
    // SUBSET of the body's, field for field; commercial attribution stays on the body; the header carries
    // the body's extensions.bazaar and nothing else under extensions.
    expect(header.accepts).toHaveLength(body.accepts.length);
    for (const [k, v] of Object.entries(header.accepts[0])) {
      if (v && typeof v === "object") expect(body.accepts[0][k], `header accepts[0].${k}`).toMatchObject(v); // header may drop informational sub-fields (decimals, symbol)
      else expect(v, `header accepts[0].${k}`).toBe(body.accepts[0][k]);
    }
    for (const k of ["scheme", "network", "amount", "asset", "payTo", "maxTimeoutSeconds"]) expect(header.accepts[0]).toHaveProperty(k);
    expect(header.accepts[0]).not.toHaveProperty("csoai_pricing");
    expect(header.extensions).toEqual({ bazaar: body.extensions.bazaar });

    const listing = (await (await x402Json({ request: new Request(`${ORIGIN}/.well-known/x402.json`), env: {} } as never)).json()) as Any;
    const entry = (listing.resources as Any[]).find((r) => new URL(r.url).pathname === PATH)!;
    expect(entry, "the door is listed").toBeTruthy();
    expect(entry.url).toBe(body.resource.url);
    // The listing convention of devsurface-fix 2e95e20c5 (coordinator ruling 5, 2026-09-26): accepts[] is the
    // v2 challenge's accepts[] verbatim, accepts_v1[] is the same entry through toV1Requirements().
    expect(entry.accepts).toEqual(body.accepts);
    expect(entry).not.toHaveProperty("accepts_v2");
    const c = body.accepts[0];
    const v1 = entry.accepts_v1[0];
    expect(v1).toMatchObject({
      scheme: c.scheme,
      network: toLegacyNetwork(c.network),
      maxAmountRequired: c.amount,
      asset: c.asset,
      payTo: c.payTo,
      resource: c.resource,
      description: c.description,
      maxTimeoutSeconds: c.maxTimeoutSeconds,
      extra: { name: c.extra.name, version: c.extra.version },
    });
    expect(entry.description).toBe(c.description);
    expect(c.csoai_pricing.sku_id).toBe("request_attestation"); // the per-request pattern, no new price
    expect(c.csoai_pricing).not.toHaveProperty("tier"); // owner ruling: no tier key on the wire
  });
});

describe("the measurement", () => {
  it("CONSISTENT when the server card's tools equal the live tools/list; the id recomputes in the shared verifier", async () => {
    fakeServer({ card: { serverInfo: { version: "1.2.3" }, tools: [{ name: "b" }, { name: "a" }] }, tools: ["a", "b"] });
    const { capsule } = await measure("https://svc.example/mcp", "TOOLS");
    expect(capsule.measurement_state).toBe("CONSISTENT");
    expect(capsule.schema).toBe("csoai.measurement-capsule/0.2");
    expect(await recomputeCapsuleId(parseLexical(JSON.stringify(capsule)))).toBe(capsule.capsule_id);
    expect(Object.values(capsule.sources as Any).every((v) => /^[0-9a-f]{64}$/.test(String(v)))).toBe(true);
    expect(JSON.stringify(capsule)).not.toMatch(/"(verdict|score|rating|grade|decision|allow|approve)"/i);
  });

  it("commits to all expected frozen rows in the actual capsule id even when the measured claim has no mapped provision", async () => {
    fakeServer({ card: { tools: ["a"] }, tools: ["a"] });
    const by_provision = Object.fromEntries(Object.entries(frozen.anchors).map(([id, hash]) =>
      [id, { frozen_sha256: hash, comparison: "COMPARABLE_CAPTURE_UNAVAILABLE", capture: null }]));
    const report = { schema: "csoai.frozen-live-comparison/1", corpus_root: frozen.corpus_root,
      normaliser_version: frozen.normaliser_version, observed_at: "2026-01-01T00:00:00Z", by_provision, documents: {} };
    const assets = { fetch: vi.fn(async (req: Request) => {
      expect(req.url).toBe("https://councilof.ai" + REPORT_PATH);
      return Response.json(report);
    }) };
    const { capsule } = await measure("https://svc.example/mcp", "TOOLS", assets);
    const observation = (capsule.observed as Any).regulatory_context;
    expect(observation).toMatchObject({ state: "REPORT_CHECKED", counts: { unavailable: 417 },
      bindings: [], global_coverage: "UNESTABLISHED", current_law_claim_state: "REVIEW_REQUIRED" });
    expect((capsule.sources as Any).regulatory_context_sha256).toBe(await sha256Hex(canonicalBytes(observation)));
    const original = capsule.capsule_id;
    expect(await recomputeCapsuleId(parseLexical(JSON.stringify(capsule)))).toBe(original);
    observation.counts.unavailable = 0;
    expect(await recomputeCapsuleId(parseLexical(JSON.stringify(capsule)))).not.toBe(original);
    expect(assets.fetch).toHaveBeenCalledOnce();
  });

  it("INCONSISTENT when they differ — it says the statements disagree, not which is true", async () => {
    fakeServer({ card: { tools: ["a", "b", "c"] }, tools: ["a", "b"] });
    const { capsule } = await measure("https://svc.example/mcp", "TOOLS");
    expect(capsule.measurement_state).toBe("INCONSISTENT");
    expect(capsule.limitations).toContain("INCONSISTENT says two public statements disagree, not which one is true");
  });

  it("UNCHECKABLE with the reason when only the live surface spoke", async () => {
    fakeServer({ card: null, tools: ["a"] });
    const { capsule } = await measure("https://svc.example/mcp", "VERSION");
    expect(capsule.measurement_state).toBe("UNCHECKABLE");
    expect((capsule.differential as Any).reason).toBe("NO_DECLARING_SURFACE");
  });
});

describe("Council tool claims are endpoint-scoped", () => {
  const free = ORIGIN + "/mcp/free";
  const full = ORIGIN + "/mcp";
  const card = (endpoint: string, names: string[]) => ({
    remotes: [{ url: endpoint }],
    _meta: { "ai.councilof/server-card": { tools_snapshot: { names } } },
  });
  function councilServer(endpoint: string, publishing: Any | null, names: string[]) {
    const reads: string[] = [];
    vi.stubGlobal("fetch", vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
      const url = String(input);
      reads.push(url);
      if (url === endpoint + "/server-card")
        return publishing ? Response.json(publishing) : new Response(null, { status: 404 });
      if (url !== endpoint) throw new Error("unexpected source: " + url);
      const method = JSON.parse(String(init?.body)).method;
      if (method === "initialize") return Response.json({result:{protocolVersion:"2025-06-18",serverInfo:{version:"1.5.0"}}});
      if (method === "tools/list") return Response.json({result:{tools:names.map(name=>({name}))}});
      if (method === "notifications/initialized") return new Response(null,{status:202});
      throw new Error("unexpected MCP method: " + method);
    }));
    return reads;
  }
  it.each([free, full])("uses only the matching tier card for %s", async (endpoint) => {
    const names = endpoint === free ? ["verify_capsule"] : ["verify_capsule", "evidence_bundle"];
    const calls = councilServer(endpoint, card(endpoint,names), names);
    const { capsule }=await measure(endpoint,"TOOLS");
    expect(capsule.measurement_state).toBe("CONSISTENT");
    expect(capsule.declared).toMatchObject({declared:[{surface:"endpoint_card_advisory",url:endpoint+"/server-card"}]});
    expect(calls).not.toContain(ORIGIN + "/.well-known/mcp/server-card.json");
  });
  it("does not compare the free runtime to a full scope declaration", async () => {
    councilServer(free,card(full,["verify_capsule","evidence_bundle"]),["verify_capsule"]);
    expect((await measure(free,"TOOLS")).capsule.measurement_state).toBe("UNCHECKABLE");
  });
  it("does not silently substitute a domain card if the scoped card is missing", async () => {
    councilServer(free,null,["verify_capsule"]);
    expect((await measure(free,"TOOLS")).capsule.measurement_state).toBe("UNCHECKABLE");
  });
  it("still flags a real difference within the same scope", async () => {
    councilServer(free,card(free,["verify_capsule","server_evidence"]),["verify_capsule"]);
    expect((await measure(free,"TOOLS")).capsule.measurement_state).toBe("INCONSISTENT");
  });
});

describe("the door", () => {
  it("preview is free: the state, unsigned, no source digests", async () => {
    fakeServer({ card: { tools: ["a"] }, tools: ["a"] });
    const { res, body } = await call("?endpoint=https://svc.example/mcp&dimension=tools&preview=1");
    expect(res.status).toBe(200);
    expect(body.capsule.measurement_state).toBe("CONSISTENT");
    expect(body.capsule.sources).toBeUndefined();
    expect(body.capsule.observed.regulatory_context).toMatchObject({
      state: "REPORT_CHECKED", scoped_provisions: 417, current_law_claim_state: "REVIEW_REQUIRED",
      official_at_use: { expected: 12, current_source_claim: "HOLD_UNCONFIRMED" },
    });
    expect(body.capsule.capsule_id).toBeNull();
    expect(body.doctrine).toBe("measurement, not endorsement");
  });

  it("the signed delivered capsule binds the receipt before a fixture settlement", async () => {
    fakeServer({ card: { tools: ["a"] }, tools: ["a"] });
    const fixtureKeys = await crypto.subtle.generateKey({ name: "Ed25519" }, true, ["sign", "verify"]) as CryptoKeyPair;
    const secret = new Uint8Array(await crypto.subtle.exportKey("pkcs8", fixtureKeys.privateKey));
    const publicKey = new Uint8Array(await crypto.subtle.exportKey("raw", fixtureKeys.publicKey));
    const verifyPayment = vi.spyOn(payments, "verifyX402Payment").mockResolvedValue({
      ok: true, mode: "x402", reason: "local fixture",
    } as Awaited<ReturnType<typeof payments.verifyX402Payment>>);
    const request = new Request(`${ORIGIN}${PATH}?endpoint=https://svc.example/mcp&dimension=TOOLS`, {
      headers: { "X-PAYMENT": "fixture" },
    });
    const res = await onRequestGet({ request, env: {
      BOARD_SIGN_KEY_PKCS8_B64: btoa(String.fromCharCode(...secret)),
    } } as never);
    expect(res.status).toBe(200);
    expect(verifyPayment).toHaveBeenCalledOnce();
    const { capsule, signature } = await res.json() as Any;
    const receipt = capsule.observed.regulatory_context;
    expect(await sha256Hex(canonicalBytes(receipt))).toBe(capsule.sources.regulatory_context_sha256);
    expect(receipt.state).toBe("REPORT_CHECKED");
    expect(signature.payload.artifact.capsule_id).toBe(await recomputeCapsuleId(parseLexical(JSON.stringify(capsule))));
    const publicHex = [...publicKey].map(byte => byte.toString(16).padStart(2, "0")).join("");
    expect(await verifyLeaf(signature.payload, signature.sha256, signature.sig_ed25519, publicHex))
      .toEqual({ sha_ok: true, sig_ok: true });
  });

  it("read before settle: an UNCHECKABLE read answers 402 again and never reaches a facilitator", async () => {
    const seen = fakeServer({ card: null, tools: ["a"] });
    const { res, body } = await call("?endpoint=https://svc.example/mcp&dimension=TOOLS", { "X-PAYMENT": "e30=" });
    expect(res.status).toBe(402);
    expect(body.csoai.read_before_settle).toMatchObject({ state: "UNCHECKABLE", settled: false });
    expect(seen.every((u) => u.startsWith("https://svc.example/"))).toBe(true);
  });

  it("refuses non-public targets before any read, and never settles bad input", async () => {
    const seen = fakeServer({ card: null, tools: [] });
    for (const ep of ["http://svc.example/mcp", "https://127.0.0.1/mcp", "https://localhost/mcp", "https://svc.internal/mcp", "https://svc.example:8443/mcp", "https://u:p@svc.example/mcp"]) {
      const { res, body } = await call(`?endpoint=${encodeURIComponent(ep)}&dimension=TOOLS&preview=1`);
      expect(res.status, ep).toBe(400);
      expect(body.settled).toBe(false);
    }
    const { res } = await call("?endpoint=https://svc.example/mcp&dimension=AUTH", { "X-PAYMENT": "e30=" });
    expect(res.status).toBe(400);
    expect(seen).toEqual([]);
  });
});
