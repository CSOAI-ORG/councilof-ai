// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import ModelsMeasured from "./ModelsMeasured";

it("finds recorded aliases without changing coverage totals and opens the exact model lookup", async () => {
  const catalogue = {
    schema: "csoai.models-measured/0.1",
    headline: { third_party_models: 2, own_models_excluded: 1, own_unconfirmed: 0 },
    models: [
      { id: "vendor/model-one", recorded_as: ["tag-one:latest"], kind: "third_party", cards: 2, axes: 1, sources: ["signed index"] },
      { id: "vendor/model-two", kind: "third_party", cards: 1, axes: 1, sources: ["signed index"] },
      { id: "council/overlay-one", kind: "own", cards: 1, axes: 1, sources: ["signed index"] },
    ],
    not_this: [],
    sources: {
      signed_card_index: { path: "/signed/card_index.json", cards_read: 4 },
      mill_cards_signed: { path: "/interop/mill-cards-signed/", files_read: 0, cards_counted: 0, rule: "" },
    },
    inputs_sha256: "0".repeat(64),
  };
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("fetch", vi.fn(async () => Response.json(catalogue)));
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  try {
    await act(async () => root.render(<ModelsMeasured />));
    const input = host.querySelector<HTMLInputElement>("#model-search")!;
    const update = async (value: string) => {
      await act(async () => {
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(input, value);
        input.dispatchEvent(new Event("input", { bubbles: true }));
      });
    };
    await update("  TAG-ONE  ");
    expect(new URLSearchParams(window.location.search).get("q")).toBe("  TAG-ONE  ");
    expect(host.querySelector('[role="status"]')?.textContent).toBe("1 matching model");
    expect(host.querySelector('[data-testid="models-measured-headline"]')?.textContent).toBe("2");
    expect(host.querySelector("#model-vendor-model-one a")?.getAttribute("href")).toBe(
      "/dashboard/?tab=home&lookup=vendor%2Fmodel-one",
    );
    expect(host.querySelector("#model-vendor-model-two")).toBeNull();
    expect(host.querySelector('[data-testid="models-own"]')).toBeNull();

    await update("not-in-catalogue");
    expect(host.querySelector('[role="status"]')?.textContent).toContain("No matching models");
    await act(async () => {
      [...host.querySelectorAll("button")].find((button) => button.textContent === "Clear search")!.click();
    });
    expect(input.value).toBe("");
    expect(new URLSearchParams(window.location.search).has("q")).toBe(false);
    expect(host.querySelectorAll("tbody tr")).toHaveLength(3);
  } finally {
    await act(async () => root.unmount());
    host.remove();
    window.history.replaceState(null, "", window.location.pathname);
    vi.unstubAllGlobals();
  }
});
