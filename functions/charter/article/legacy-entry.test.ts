import { describe, expect, it } from "vitest";
import { onRequestGet, onRequestHead } from "./[id]";

describe("withdrawn website charter index", () => {
  it.each(["1", "32", "52"])("preserves withdrawal and links to edition selection for %s", async (id) => {
    const response = onRequestGet({ request: new Request("https://example.org/"), params: { id } });
    expect(response.status).toBe(410);
    expect(response.headers.get("x-robots-tag")).toBe("noindex");
    expect(response.headers.get("location")).toBeNull();
    expect(await response.text()).toContain('href="/operational-charter/#charter-editions"');
  });

  it.each(["0", "001", "53", "<tag>"])("returns 404 for %s", (id) => {
    expect(onRequestGet({ request: new Request("https://example.org/"), params: { id } }).status).toBe(404);
  });

  it("preserves withdrawal on HEAD", async () => {
    const response = await onRequestHead({
      params: { id: "32" }, request: new Request("https://example.org/charter/article/32", { method: "HEAD" }),
    });
    expect(response.status).toBe(410);
    expect(await response.text()).toBe("");
  });
});
