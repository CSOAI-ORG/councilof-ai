import { describe, expect, it } from "vitest";
import { OBLIGATION_KEYWORDS, normalizeEvidenceText, matchesEvidenceKeyword, matchesAnyEvidenceKeyword } from "./obligation-keywords.mjs";

describe("canonical evidence obligation keyword matching", () => {
  it("normalizes punctuation without merging adjacent tokens", () => {
    expect(normalizeEvidenceText("XRPL EUR.gh jurisdiction:permissionless")).toBe("xrpl eur gh jurisdiction permissionless");
    expect(matchesEvidenceKeyword("jurisdiction:permissionless", "ict")).toBe(false);
    expect(matchesEvidenceKeyword("ICT third-party risk", "ict")).toBe(true);
    expect(matchesEvidenceKeyword("non-ICT third-party risk", "ict")).toBe(true);
  });
  it("preserves punctuation-separated phrases", () => {
    expect(matchesEvidenceKeyword("agent.disclosure", "agent.disclosure")).toBe(true);
    expect(matchesEvidenceKeyword("art50_marking", "art50")).toBe(true);
    expect(matchesEvidenceKeyword("model-card", "model card")).toBe(true);
  });
  it("keeps Article 50 relevance narrow", () => {
    expect(matchesAnyEvidenceKeyword("GSPC custody-disclosure UNMEASURED coverage", OBLIGATION_KEYWORDS["article-50"])).toBe(false);
    expect(matchesAnyEvidenceKeyword("Issuer reserve transparency report", OBLIGATION_KEYWORDS["article-50"])).toBe(false);
    expect(matchesAnyEvidenceKeyword("Anthropic art50_marking", OBLIGATION_KEYWORDS["article-50"])).toBe(true);
  });
  it("exposes the four canonical obligation vocabularies", () => {
    expect(Object.keys(OBLIGATION_KEYWORDS).sort()).toEqual(["article-50", "article-53", "cra", "dora"]);
    expect(OBLIGATION_KEYWORDS.dora).toContain("ict");
  });
});
