import { describe, it, expect } from "vitest";
import { checkBundleFreshness } from "../check-evidence-bundle-freshness.mjs";

describe("check-evidence-bundle-freshness (E3)", () => {
  const sampleBundle = {
    cards: {
      c1: {
        card: {
          sha256: "1".repeat(64),
          sig_ed25519: "a".repeat(128),
          subject: "art50 synthetic marking probe",
          surface: "art50",
          tags: ["c2pa", "watermark"],
          as_of: "2026-10-28T12:00:00Z",
        },
      },
      c2: {
        card: {
          sha256: "2".repeat(64),
          sig_ed25519: "b".repeat(128),
          subject: "frontier model provider behaviour",
          surface: "system-card",
          tags: ["gpai", "dora", "cra", "vulnerability"],
          as_of: "2026-10-30T12:00:00Z",
        },
      },
    },
  };

  it("reports FRESH when all four obligations have cards within 14 days", () => {
    const res = checkBundleFreshness(sampleBundle, {
      nowIso: "2026-11-03T03:50:00Z",
      maxAgeDays: 14,
    });
    expect(res.ok).toBe(true);
    expect(res.obligations.every((o) => o.status === "FRESH")).toBe(true);
  });

  it("does not count ICT embedded in jurisdiction as DORA evidence", () => {
    const bundle = { cards: { xrpl: { card: {
      sha256: "3".repeat(64), sig_ed25519: "c".repeat(128),
      subject: "XRPL EUR.gh public state", surface: "xrpl.asset.state",
      tags: ["jurisdiction:permissionless"], as_of: "2026-12-06T00:00:00Z",
    } } } };
    const res = checkBundleFreshness(bundle, { nowIso: "2026-12-07T00:00:00Z", maxAgeDays: 14 });
    expect(res.obligations.find((o) => o.obligation === "dora")).toMatchObject({
      card_count: 0, newest_as_of: null, status: "STALE",
    });
  });

  it("recognizes ICT as a standalone DORA term", () => {
    const bundle = { cards: { ict: { card: {
      sha256: "4".repeat(64), sig_ed25519: "d".repeat(128),
      subject: "ICT third-party risk oversight", surface: "public.notice",
      tags: [], as_of: "2026-12-06T00:00:00Z",
    } } } };
    const res = checkBundleFreshness(bundle, { nowIso: "2026-12-07T00:00:00Z", maxAgeDays: 14 });
    expect(res.obligations.find((o) => o.obligation === "dora")).toMatchObject({
      card_count: 1, newest_as_of: "2026-12-06T00:00:00Z", status: "FRESH",
    });
  });

  it("does not treat a future timestamp as a fresh measurement", () => {
    const syntheticFuture = structuredClone(sampleBundle);
    syntheticFuture.cards.c1.card.as_of = "2026-12-10T00:00:00Z";
    syntheticFuture.cards.c2.card.as_of = "2026-12-10T00:00:00Z";
    const res = checkBundleFreshness(syntheticFuture, {
      nowIso: "2026-11-23T07:00:00Z",
      maxAgeDays: 14,
    });
    expect(res.ok).toBe(false);
    expect(res.obligations.every(o => o.status === "STALE")).toBe(true);
  });

  it("reports STALE when newest card exceeds maxAgeDays", () => {
    const res = checkBundleFreshness(sampleBundle, {
      nowIso: "2026-12-01T00:00:00Z",
      maxAgeDays: 14,
    });
    expect(res.ok).toBe(false);
    expect(res.obligations.some((o) => o.status === "STALE")).toBe(true);
  });
});
