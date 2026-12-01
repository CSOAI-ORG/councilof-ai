// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import LobbyArt50Pane from "./LobbyArt50Pane";

vi.mock("@/lib/payEveryDoor", () => ({ MAYBE_SETTLED_LINE: "Settlement is unconfirmed.", payDoor: vi.fn(), quoteDoor: vi.fn() }));
vi.mock("@/lib/x402Wallet", () => ({ discoverEIP6963: vi.fn(), formatPaymentAmount: () => "fixture terms" }));

const publicUrl = "https://example.test/owned-fixture.png";
const digest = "a".repeat(64);
const preview = {
  mode: "preview", signed: false, fetched_at: "2026-11-29T00:00:00Z",
  measurement: {
    subject: { sha256: digest, bytes: 14, container: "PNG", source: "url", url: publicUrl },
    checked: [{ method: "c2pa.manifest-store", result: "NOT_DETECTED" }],
    unmeasured: ["watermark.keyed"], gaps: { "watermark.keyed": "Fixture detector unavailable" },
    statements: ["Fixture observation only"],
  },
  law: { text: "Fixture", text_sha256: digest, sources: { eur_lex: "https://example.test/source" } },
};

let host: HTMLDivElement;
let root: Root;
const fetchMock = vi.fn(async (_input: RequestInfo | URL): Promise<Response> => { throw new Error("Unexpected offline-test request"); });
const reply = (value: unknown) => new Response(JSON.stringify(value), { status: 200, headers: { "content-type": "application/json" } });

beforeEach(async () => {
  fetchMock.mockReset();
  fetchMock.mockImplementation(async () => { throw new Error("Unexpected offline-test request"); });
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  window.history.replaceState({}, "", "/dashboard/?tab=art50");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await act(async () => { root.render(<LobbyArt50Pane />); });
});

afterEach(async () => {
  await act(async () => { root.unmount(); });
  host.remove();
  vi.unstubAllGlobals();
});

async function fill(id: string, value: string) {
  const input = host.querySelector<HTMLInputElement>(`#${id}`)!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(input, value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

function button(label: string): HTMLButtonElement {
  const found = [...host.querySelectorAll("button")].find(node => node.textContent?.includes(label));
  expect(found).toBeDefined();
  return found!;
}

async function readPreview() {
  fetchMock.mockResolvedValueOnce(reply(preview));
  await fill("coai-a50-url", publicUrl);
  await act(async () => { button("Measure (free preview, unsigned)").click(); });
}

describe("Article 50 preview and returned-record semantics", () => {
  it("describes the initial action as unsigned and keeps an empty request disabled", () => {
    expect(host.textContent).toContain("The free preview returns unsigned observations and a reported fetch time");
    expect(host.textContent).toContain("Any C2PA signature result concerns the inspected asset; the preview itself remains unsigned");
    expect(host.textContent).not.toContain("independently signed, timestamped measurement");
    expect(button("Measure (free preview, unsigned)").disabled).toBe(true);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("shows an unsigned observation and keeps a separately requested record qualified", async () => {
    await readPreview();
    expect(fetchMock).toHaveBeenCalledExactlyOnceWith(`/api/art50/marking-evidence?preview=1&url=${encodeURIComponent(publicUrl)}`);
    expect(host.textContent).toContain("Unsigned preview · fetched at 2026-11-29T00:00:00Z");
    expect(host.textContent).toContain("Fixture observation only");
    expect(host.textContent).toContain("The pack is a separate read of this URL and can differ from the preview");
    expect(host.textContent).toContain("a fetch-time field alone does not establish an independent timestamp or the signer's identity");
    expect(host.textContent).not.toContain("Pack returned");
  });

  it.each([false, true])("uses the returned signature state without claiming independent verification: signed=%s", async signed => {
    await readPreview();
    fetchMock.mockResolvedValueOnce(reply({
      mode: "invoice-gbp", signed, unsigned_reason: signed ? null : "Fixture signature unavailable", bytes: 14,
      payment: { mode: "invoice-gbp", reference: "offline-fixture-only" },
      card: { sha256: digest, sig_ed25519: signed ? "fixture-only" : null },
    }));
    await fill("coai-a50-org", "Owned fixture");
    await act(async () => { button("Commission (GBP invoice)").click(); });
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(host.textContent).toContain(signed ? "Pack returned · signature reported" : "Pack returned · unsigned");
    expect(host.textContent).toContain("14 bytes of record payload");
    expect(host.textContent).not.toContain("bytes of signed payload");
    expect(host.textContent).not.toContain("independently signed");
  });
});
