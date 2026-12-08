import { describe, expect, it } from "vitest";
import {
  FROZEN_CENSUS_CAPSULE,
  classifyRemoteUrl,
  evaluateLiveMcpServer,
  isOwnPartyTarget,
  jcsSerialize,
  sha256Hex,
} from "./mcp-census";

describe("/api/mcp-census", () => {
  it("reproduces the frozen 83,110-server JCS capsule_id byte-for-byte", async () => {
    const { capsule_id, ...body } = FROZEN_CENSUS_CAPSULE;
    const recomputed = await sha256Hex(jcsSerialize(body));
    expect(recomputed).toBe(capsule_id);
    expect(FROZEN_CENSUS_CAPSULE.definition.population.size).toBe(83110);
  });

  it("refuses to score own-party CSOAI and MEOK entries per Alignment Core", async () => {
    expect(isOwnPartyTarget("io.github.CSOAI-ORG/eudi-wallet-mcp")).toBe(true);
    expect(isOwnPartyTarget("ai.councilof/gspc")).toBe(true);
    const res = await evaluateLiveMcpServer("io.github.CSOAI-ORG/eudi-wallet-mcp");
    expect(res.status).toBe(200);
    expect(res.body.own_party_excluded).toBe(true);
  });

  it("flags localhost and plaintext HTTP remotes while passing HTTPS", () => {
    expect(classifyRemoteUrl("https://compare.ac/api/mcp")).toBe("https_ok");
    expect(classifyRemoteUrl("http://localhost:8080/mcp")).toBe("localhost_or_placeholder");
    expect(classifyRemoteUrl("http://remote.vendor.io/mcp")).toBe("insecure_plaintext_http");
  });

  it("evaluates a synthetic external registry server and emits a valid JCS capsule_id", async () => {
    const mockFetch: typeof fetch = async (input: any) => {
      const u = String(input);
      if (u.includes("registry.modelcontextprotocol.io")) {
        return new Response(
          JSON.stringify({
            server: {
              name: "org.example-ext/demo-mcp",
              version: "1.2.0",
              repository: { url: "https://github.com/example-ext/demo-mcp" },
              remotes: [{ type: "streamable-http", url: "https://mcp.demo-ext.org/v1" }],
              packages: [{ registryType: "npm", identifier: "@demo-ext/mcp", version: "1.2.0" }],
            },
          }),
          { status: 200 },
        );
      }
      if (u.includes("registry.npmjs.org")) {
        return new Response(null, { status: 200 });
      }
      return new Response(null, { status: 404 });
    };

    const res = await evaluateLiveMcpServer("org.example-ext/demo-mcp", mockFetch);
    expect(res.status).toBe(200);
    const cap = res.body.capsule as any;
    expect(cap.checks.every((c: any) => c.failed === 0)).toBe(true);
    const { capsule_id, ...rest } = cap;
    expect(await sha256Hex(jcsSerialize(rest))).toBe(capsule_id);
  });
});
