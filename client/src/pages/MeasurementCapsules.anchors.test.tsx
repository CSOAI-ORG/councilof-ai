import { afterEach, describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { loadAnchors, RekorReceiptList } from "./MeasurementCapsules";

vi.mock("@/lib/utils", () => ({ setMetaDescription: () => undefined }));
vi.mock("@/components/PlainEmail", () => ({ default: () => null }));

const hf = "https://huggingface.co";
const dir = "measurement-index/2026-11-28";
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status });

function listedReceipts(receipts: Record<string, () => Response>, days = true) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url === `${hf}/api/datasets/csoai/evidence-index/tree/main/measurement-index`) {
      return json(days ? [{ type: "directory", path: dir }] : []);
    }
    if (url === `${hf}/api/datasets/csoai/evidence-index/tree/main/${dir}`) {
      return json([{ type: "file", path: `${dir}/measurement-index-v0.2-2026-11-28.json` }, ...Object.keys(receipts).map(name => ({ type: "file", path: `${dir}/${name}` }))]);
    }
    if (url === `${hf}/api/datasets/csoai/evidence-index/commits/main`) return json([]);
    const prefix = `${hf}/datasets/csoai/evidence-index/resolve/main/${dir}/`;
    const receipt = url.startsWith(prefix) ? receipts[url.slice(prefix.length)] : undefined;
    if (receipt) return receipt();
    throw new Error(`Unexpected fixture URL: ${url}`);
  }));
}

afterEach(() => vi.unstubAllGlobals());

describe("Listed Rekor evidence cannot disappear when its contents are unavailable", () => {
  it("preserves a listed receipt and its link after HTTP 401", async () => {
    listedReceipts({ "day.rekor-receipt.json": () => json({}, 401) });
    const anchors = await loadAnchors();
    expect(anchors.rekor).toHaveLength(1);
    expect(anchors.rekor[0].logIndex).toBeNull();
    const html = renderToStaticMarkup(<RekorReceiptList anchors={anchors} />);
    expect(html).toContain("Listed, but receipt unavailable or malformed");
    expect(html).toContain(`${dir}/day.rekor-receipt.json`);
    expect(html).not.toContain("No Rekor receipt");
  });

  it.each([{}, null, [], { logIndex: -1 }, { logIndex: 1.5 }, { logIndex: "4" }].map(body => ({ body })))("keeps a malformed receipt visible: $body", async ({ body }) => {
    listedReceipts({ "bad.rekor-receipt.json": () => json(body) });
    const anchors = await loadAnchors();
    const html = renderToStaticMarkup(<RekorReceiptList anchors={anchors} />);
    expect(anchors.rekor).toHaveLength(1);
    expect(html).toContain("its contents could not be checked");
    expect(html).not.toContain("No Rekor receipt");
  });

  it("keeps invalid JSON distinct from a successful empty listing", async () => {
    listedReceipts({ "broken.rekor-receipt.json": () => new Response("not json", { status: 200 }) });
    const broken = await loadAnchors();
    expect(renderToStaticMarkup(<RekorReceiptList anchors={broken} />)).toContain("Listed, but");
    listedReceipts({});
    const empty = await loadAnchors();
    expect(renderToStaticMarkup(<RekorReceiptList anchors={empty} />)).toBe("No Rekor receipt was listed for the newest published index day.");
  });

  it("shows a valid zero log index beside an unreadable receipt", async () => {
    listedReceipts({
      "good.rekor-receipt.json": () => json({ logIndex: 0, subject: "Published index" }),
      "unreadable.rekor-receipt.json": () => json({}, 503),
    });
    const anchors = await loadAnchors();
    const html = renderToStaticMarkup(<RekorReceiptList anchors={anchors} />);
    expect(anchors.rekor).toHaveLength(2);
    expect(html).toContain("https://search.sigstore.dev/?logIndex=0");
    expect(html).toContain("Published index");
    expect(html).toContain("Listed, but");
  });

  it("does not infer publication absence without a measurement-index day", async () => {
    listedReceipts({}, false);
    const anchors = await loadAnchors();
    expect(renderToStaticMarkup(<RekorReceiptList anchors={anchors} />)).toContain("publication is uncheckable");
  });

  it("holds the whole anchor read when the required listing is unavailable", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json({}, 401)));
    await expect(loadAnchors()).rejects.toThrow("answered 401");
  });
});
