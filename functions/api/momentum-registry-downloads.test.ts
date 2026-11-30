import { describe, expect, it } from "vitest";
import { registryDownloadFigures, type Deps } from "./_momentum";

const now = new Date("2026-11-30T04:00:00Z");
const as_of = "2026-11-29T16:00:00Z";
const census = () => ({
  schema: "csoai.distribution/0.1", as_of,
  by_entity: { downloads_all_time: {
    csoai: { state: "READ", value: 1_250_000, covered: 2, attempted: 2, as_of },
    meok: { state: "PARTIAL", value: 2_900_000, covered: 1, attempted: 2, as_of },
  } },
  packages: [
    { entity: "csoai", downloads_all_time: 250_000 },
    { entity: "csoai", downloads_all_time: 1_000_000 },
    { entity: "meok", downloads_all_time: 2_900_000 },
    { entity: "meok", downloads_all_time: null },
    { entity: "joint", downloads_all_time: 99_000_000 },
    { entity: "unattributed", downloads_all_time: 99_000_000 },
  ],
});
const deps = (body: unknown, at = now, status = 200): Deps => ({
  origin: "https://councilof.ai", now: () => at,
  fetch: (async (url: string) => {
    expect(url).toBe("https://councilof.ai/interop/distribution-latest.json");
    return new Response(JSON.stringify(body), { status });
  }) as typeof fetch,
});

describe("compact footer registry figures", () => {
  it("keeps publishing labels, cumulative windows and partial coverage separate", async () => {
    const result = await registryDownloadFigures(deps(census()));
    expect(result.ok).toBe(true);
    if (!result.ok) throw new Error(result.reason);
    expect(result.value.figs.map(f => [f.id, f.value, f.lower_bound])).toEqual([
      ["registry_csoai_all_time", 1_250_000, false],
      ["registry_meok_all_time", 2_900_000, true],
    ]);
    expect(result.value.figs[1].display).toMatch(/^≥ /);
    expect(result.value.figs[1].source_label).toContain("1 of 2");
    for (const fig of result.value.figs) {
      expect(fig.as_of).toBe(as_of);
      expect(fig.detail).toContain("automated traffic and service reads");
      expect(fig.detail).toContain("not people or customers");
    }
  });
  it("withholds a total that disagrees with the actual package rows", async () => {
    const body = census(); body.by_entity.downloads_all_time.csoai.value += 1;
    const result = await registryDownloadFigures(deps(body));
    if (!result.ok) throw new Error(result.reason);
    expect(result.value.figs.map(f => f.id)).toEqual(["registry_meok_all_time"]);
    expect(result.value.omitted[0].id).toBe("registry_csoai_all_time");
  });
  it("does not refresh a census date or print future or stale counts", async () => {
    for (const at of [new Date("2026-11-29T15:59:59Z"), new Date("2026-12-01T16:00:01Z")]) {
      expect((await registryDownloadFigures(deps(census(), at))).ok).toBe(false);
    }
  });
  it("reports an unavailable source instead of a zero", async () => {
    const result = await registryDownloadFigures(deps({}, now, 503));
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.reason).toContain("HTTP 503");
  });
});
