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
  it("leaves the datasets our own services read out of the CSOAI figure, from the census's own rows", async () => {
    // Live census of 30 Nov 2026: 521,556 of CSOAI's 1,024,133 cumulative events were of the ten datasets our
    // own Pages functions and jobs read, and the footer printed "1M+" for CSOAI. Those rows stay apart.
    const body = census();
    body.packages.push(
      { entity: "csoai", registry: "huggingface", repo_type: "dataset", name: "csoai/evidence-index", downloads_all_time: 400_000 } as any,
      { entity: "csoai", registry: "huggingface", repo_type: "dataset", name: "csoai/hub-queue", downloads_all_time: null } as any,
      // Same name on another registry is not a self-read dataset.
      { entity: "csoai", registry: "pypi", name: "csoai/evidence-index", downloads_all_time: 5_000 } as any,
    );
    body.by_entity.downloads_all_time.csoai = { state: "PARTIAL", value: 1_655_000, covered: 4, attempted: 5, as_of };
    const result = await registryDownloadFigures(deps(body));
    if (!result.ok) throw new Error(result.reason);
    const csoai = result.value.figs.find(f => f.id === "registry_csoai_all_time")!;
    expect(csoai.value).toBe(1_255_000);
    expect(csoai.lower_bound).toBe(false); // the only unanswered counter was a self-read dataset
    expect(csoai.display).toBe("1.2M+");
    expect(csoai.display_sr).toBe("1,255,000");
    expect(csoai.source_label).toBe("Published census · 3 of 3 CSOAI-labelled counters answered · 2 Hugging Face datasets our own services read left out");
    expect(csoai.detail).toContain("400,000 events in the same census");
    expect(csoai.detail).toContain("never added back");
    const meok = result.value.figs.find(f => f.id === "registry_meok_all_time")!;
    expect([meok.value, meok.lower_bound, meok.source_label]).toEqual([2_900_000, true, "Published census · 1 of 2 MEOK-labelled counters answered"]);
    expect(meok.detail).not.toContain("left out");
  });
  it("omits the CSOAI figure rather than print zero when only self-read datasets answered", async () => {
    const body = census();
    body.packages = body.packages.filter(p => p.entity !== "csoai");
    body.packages.push({ entity: "csoai", registry: "huggingface", repo_type: "dataset", name: "csoai/evidence-index", downloads_all_time: 400_000 } as any);
    body.by_entity.downloads_all_time.csoai = { state: "READ", value: 400_000, covered: 1, attempted: 1, as_of };
    const result = await registryDownloadFigures(deps(body));
    if (!result.ok) throw new Error(result.reason);
    expect(result.value.figs.map(f => f.id)).toEqual(["registry_meok_all_time"]);
    expect(result.value.omitted[0]).toEqual({ id: "registry_csoai_all_time", reason: expect.stringContaining("our own services read") });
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
