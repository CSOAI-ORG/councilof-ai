import { afterEach, describe, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import MeasurementCapsules, { loadAnchors, RekorReceiptList } from "./MeasurementCapsules";

vi.mock("@/lib/utils", () => ({ setMetaDescription: () => undefined }));
vi.mock("@/components/PlainEmail", () => ({ default: () => null }));
vi.mock("wouter", () => ({ Link: ({ href, children }: { href: string; children?: ReactNode }) => <a href={href}>{children}</a> }));

const origin = "https://huggingface.co";
const treeBase = `${origin}/api/datasets/csoai/evidence-index/tree/main/`;
const resolveBase = `${origin}/datasets/csoai/evidence-index/resolve/main/`;
const dir = (date: string) => `measurement-index/${date}`;
const directory = (path: string) => ({ type: "directory", path });
const file = (path: string) => ({ type: "file", path });
const index = (date: string) => `${dir(date)}/measurement-index-v0.2-${date}.json`;
const head = (date: string) => `${dir(date)}/measurement-index-chain-head-${date}.json`;
const receipt = (date: string) => `${dir(date)}/index.rekor-receipt.json`;

function fixture(listing: unknown, trees: Record<string, unknown>, bodies: Record<string, unknown> = {}) {
  const fetcher = vi.fn(async (raw: string) => {
    const url = String(raw);
    let body: unknown;
    if (url === treeBase + "measurement-index") body = listing;
    else if (url === `${origin}/api/datasets/csoai/evidence-index/commits/main`) body = [];
    else if (url.startsWith(treeBase) && Object.prototype.hasOwnProperty.call(trees, url.slice(treeBase.length))) body = trees[url.slice(treeBase.length)];
    else if (url.startsWith(resolveBase) && Object.prototype.hasOwnProperty.call(bodies, url.slice(resolveBase.length))) body = bodies[url.slice(resolveBase.length)];
    else throw new Error(`Unexpected fixture request: ${url}`);
    return new Response(JSON.stringify(body), { status: 200 });
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
afterEach(() => vi.unstubAllGlobals());

describe("Capsule anchor day selection follows published dated indexes", () => {
  it("ignores pulse, invalid calendar dates and nested directories; selects the real newest index and its receipt", async () => {
    const newest = "2026-11-29";
    const fetcher = fixture([
      directory(dir("pulse")), directory(dir("2026-02-30")), directory(dir("9999-99-99")),
      directory(dir("archive/2026-12-01")), file(dir("2026-12-01")),
      directory(dir("2026-11-28")), directory(dir(newest)), directory(dir(newest)),
    ], {
      [dir(newest)]: [file(index(newest)), file(head(newest)), file(receipt(newest))],
    }, {
      [head(newest)]: { head_date: newest },
      [receipt(newest)]: { logIndex: 0, subject: "Actual newest published index" },
    });
    const anchors = await loadAnchors();
    expect(anchors.day).toBe(newest);
    expect(anchors.indexFile).toBe(index(newest));
    expect(anchors.headFile).toBe(head(newest));
    expect(anchors.rekor).toMatchObject([{ path: receipt(newest), logIndex: 0 }]);
    expect(renderToStaticMarkup(<RekorReceiptList anchors={anchors} />)).toContain("Actual newest published index");
    expect(fetcher.mock.calls.filter(([url]) => url === treeBase + dir(newest))).toHaveLength(1);
    expect(fetcher.mock.calls.some(([url]) => /pulse|9999|archive|2026-02-30/.test(url))).toBe(false);
  });

  it("does not let an incomplete newer folder or mismatched index filename displace the newest published index", async () => {
    const newer = "2026-11-30", actual = "2026-11-29";
    fixture([directory(dir(newer)), directory(dir(actual))], {
      [dir(newer)]: [file(`${dir(newer)}/measurement-index-v0.2-2026-11-29.json`), file(head(newer)), file(receipt(newer))],
      [dir(actual)]: [file(index(actual)), file(receipt(actual))],
    }, {
      [head(newer)]: { head_date: newer },
      [receipt(actual)]: { logIndex: 29 },
    });
    const anchors = await loadAnchors();
    expect(anchors.day).toBe(actual);
    expect(anchors.indexFile).toBe(index(actual));
    expect(anchors.headFile).toBe(head(newer));
    expect(anchors.rekor.map(r => r.path)).toEqual([receipt(actual)]);
  });

  it("keeps an older available chain head separate and never borrows its receipts for the newest index day", async () => {
    const newest = "2026-11-29", older = "2026-11-28";
    fixture([directory(dir(newest)), directory(dir(older))], {
      [dir(newest)]: [file(index(newest))],
      [dir(older)]: [file(index(older)), file(head(older)), file(receipt(older))],
    }, { [head(older)]: { head_date: older } });
    const anchors = await loadAnchors();
    expect(anchors.day).toBe(newest);
    expect(anchors.headFile).toBe(head(older));
    expect(anchors.rekor).toEqual([]);
    expect(renderToStaticMarkup(<RekorReceiptList anchors={anchors} />)).toContain("No Rekor receipt was listed");
  });

  it("does not infer receipt absence when no matching published index was found", async () => {
    fixture([directory(dir("pulse")), directory(dir("2026-11-29"))], {
      [dir("2026-11-29")]: [directory(index("2026-11-29")), file(`${dir("2026-11-29")}/notes.json`)],
    });
    const anchors = await loadAnchors();
    expect(anchors.day).toBeNull();
    expect(anchors.indexFile).toBeNull();
    expect(renderToStaticMarkup(<RekorReceiptList anchors={anchors} />)).toContain("publication is uncheckable");
  });

  it.each([null, {}, [null], [{ type: "directory", path: 29 }]].map(listing => ({ listing })))("does not reinterpret malformed required listings as empty: $listing", async ({ listing }) => {
    fixture(listing, {});
    await expect(loadAnchors()).rejects.toThrow(/listing.*malformed/);
  });

  it("does not hide a listed malformed chain head as no published head", async () => {
    const day = "2026-11-29";
    fixture([directory(dir(day))], { [dir(day)]: [file(index(day)), file(head(day))] }, { [head(day)]: null });
    await expect(loadAnchors()).rejects.toThrow("Listed chain head is unavailable or malformed");
  });

  it("describes chain/anchor reads without claiming verified timestamp binding for the current index", () => {
    const html = renderToStaticMarkup(<MeasurementCapsules />);
    expect(html).toContain("publisher&#x27;s chain and anchor records");
    expect(html).toContain("does not verify timestamp proofs or establish their binding to the current index");
    expect(html).toContain("Published timestamp");
    expect(html).toContain("separate checks of their proof, completion and exact subject bytes");
    expect(html).not.toContain("and is timestamped");
    expect(html).not.toContain("anchored in public logs that show");
  });
});
