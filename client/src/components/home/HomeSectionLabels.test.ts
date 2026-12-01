import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const read = (f: string) => readFileSync(resolve(__dirname, f), "utf8");
const sections = ["HomeResults.tsx", "HomeProducts.tsx", "HomeEvidence.tsx", "HomeDevelopers.tsx", "HomePublicJourney.tsx"];

describe("home section labels and the living board", () => {
  it("uses section names without decorative numbering", () => {
    for (const f of sections) expect(read(f), f).not.toMatch(/className="hp-eyebrow">\d{2} \//);
    const hero = read("HomeHero.tsx");
    expect(hero).not.toMatch(/<span>\d{2}<\/span>/);
    expect(hero).toMatch(/href="#developers">\s*For developers/);
  });

  it("keeps the report band from rendering a second board", () => {
    expect(read("HomeMine.tsx")).not.toContain("LivingBoardStrip");
    expect(read("HomeResults.tsx")).not.toContain("LivingBoardStrip");
  });
});
