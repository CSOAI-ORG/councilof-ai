import { describe, expect, it } from "vitest";
import { publicSourceUrl } from "./darkSource";

describe("publicSourceUrl", () => {
  it("suppresses the retired CouncilofAI-CSOAI account while keeping live CSOAI-ORG links", () => {
    expect(publicSourceUrl("https://github.com/CouncilofAI-CSOAI/y")).toBeNull();
    expect(publicSourceUrl("https://github.com/councilofai-csoai/x")).toBeNull();
    expect(publicSourceUrl("https://github.com/CSOAI-ORG/a2a-governance-bridge-mcp")).toBe(
      "https://github.com/CSOAI-ORG/a2a-governance-bridge-mcp"
    );
    expect(publicSourceUrl("https://github.com/csoai-org/x")).toBe("https://github.com/csoai-org/x");
  });
  it("keeps every other source", () => {
    expect(publicSourceUrl("https://pypi.org/project/claimguard/")).toBe("https://pypi.org/project/claimguard/");
    expect(publicSourceUrl("https://github.com/modelcontextprotocol/servers")).toBe("https://github.com/modelcontextprotocol/servers");
    expect(publicSourceUrl(undefined)).toBeNull();
  });
});
