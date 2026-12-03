import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { DISCUSS_MEASUREMENT_LINK, PRIMARY_LINKS } from "./HeaderNav";

const header = readFileSync(resolve(__dirname, "Header.tsx"), "utf8");

describe("header measurement-enquiry door (site audit 2026-12-01, P0-6)", () => {
  it("opens a conversation on /contact/ rather than a pay flow", () => {
    expect(DISCUSS_MEASUREMENT_LINK.href).toBe("/contact/?arm=run");
    expect(DISCUSS_MEASUREMENT_LINK.name).toBe("Discuss a measurement");
  });

  it("says measurement, never certify or attest, and prints no price", () => {
    expect(DISCUSS_MEASUREMENT_LINK.name).not.toMatch(/certif|attest|book|pay|£|\$|€|\d/i);
  });

  it("renders on desktop and in the mobile menu", () => {
    expect(header).toContain('data-testid="header-discuss-measurement"');
    expect(header).toContain('data-testid="mobile-discuss-measurement"');
    expect(header).not.toContain("header-book-measurement");
  });

  it("leaves PRIMARY_LINKS (and so the static-shell header) unchanged", () => {
    expect(PRIMARY_LINKS.map((l) => l.href)).not.toContain("/contact/?arm=run");
  });
});
