import { describe, expect, it } from "vitest";
import { capsulesFigure, EVIDENCE_INDEX, HF, type Deps } from "./_momentum";

const DAY = "2026-12-08";
const AS_OF = `${DAY}T02:10:09Z`;
const DIR = `measurement-index/${DAY}`;
const INDEX = `${DIR}/measurement-index-v0.2-${DAY}.json`;
const BASE = `${HF}/datasets/${EVIDENCE_INDEX}/resolve/main/`;
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

function deps(index: unknown): Deps {
  const files = [INDEX, INDEX.replace(/\.json$/, ".signed.json"), `${INDEX}.ots`];
  const routes: Record<string, () => Response> = {
    [`${HF}/api/datasets/${EVIDENCE_INDEX}/tree/main/measurement-index`]: () => json([{ type: "directory", path: DIR }]),
    [`${HF}/api/datasets/${EVIDENCE_INDEX}/tree/main/${DIR}`]: () => json(files.map(path => ({ type: "file", path }))),
    [`${BASE}${INDEX}`]: () => json(index),
  };
  return {
    origin: "https://councilof.ai",
    now: () => new Date("2026-12-08T03:00:00Z"),
    fetch: (async input => routes[String(input)]?.() ?? json({ error: "unexpected fixture URL" }, 404)) as typeof fetch,
  };
}

describe("capsule figure states the date of the newest batch under a daily re-signed index", () => {
  it("names the newest batch and the sources not updated when they are older than the index day", async () => {
    const result = await capsulesFigure(deps({
      as_of: AS_OF, n_capsules_total: 10629,
      freshness: {
        adapters: { a2a_card: { state: "CARRIED", last_good_date: "2026-11-04" }, tool_drift: { state: "NOT_UPDATED", last_good_date: "2026-10-24" } },
        not_updated: ["claim_watch@2026-10-25", "tool_drift@2026-10-24"],
      },
    }));
    expect(result.ok).toBe(true);
    if (!result.ok) throw new Error(result.reason);
    expect(result.value.fig.newest_item_date).toBe("2026-11-04");
    expect(result.value.fig.detail).toContain("newest capsule batch 2026-11-04");
    expect(result.value.fig.detail).toContain("2 daily sources not updated");
  });
  it("adds nothing when the index carries no freshness block", async () => {
    const result = await capsulesFigure(deps({ as_of: AS_OF, n_capsules_total: 10629 }));
    expect(result.ok).toBe(true);
    if (!result.ok) throw new Error(result.reason);
    expect(result.value.fig.newest_item_date).toBeUndefined();
    expect(result.value.fig.detail).not.toContain("newest capsule batch");
  });
});

it("keeps outstanding sources visible even on a same-day batch", async () => {
  const r = await capsulesFigure(deps({
    as_of: AS_OF, n_capsules_total: 10635,
    pending_source: [{ adapter: "a" }, { adapter: "b" }],
    freshness: { adapters: { self_parity: { state: "FRESH", last_good_date: DAY } }, not_updated: ["a@2026-10-25"] },
  }));
  if (!r.ok) throw new Error(r.reason);
  expect(r.value.fig.newest_item_date).toBe(DAY);
  expect(r.value.fig.pending_source_count).toBe(2);
  expect(r.value.fig.detail).toContain("1 daily source not updated");
});
