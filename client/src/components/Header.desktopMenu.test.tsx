// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { Router } from "wouter";
import { memoryLocation } from "wouter/memory-location";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Header } from "./Header";

vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => ({ user: null, logout: vi.fn() }) }));

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  // The tested menu names contain no selector escapes; jsdom does not supply CSS.escape.
  vi.stubGlobal("CSS", { escape: (value: string) => value });
  vi.useFakeTimers();
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  const { hook } = memoryLocation({ path: "/" });
  act(() => root.render(<Router hook={hook}><Header /></Router>));
});
afterEach(() => {
  act(() => root.unmount());
  container.remove();
  vi.clearAllTimers();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

function trigger(name = "Products") {
  return container.querySelector<HTMLButtonElement>(`[data-nav-trigger="${name}"]`)!;
}
function panel() {
  return container.querySelector("#nav-panel-products");
}
function hover(button = trigger()) {
  act(() => button.dispatchEvent(new MouseEvent("mouseover", { bubbles: true })));
}
function click(button = trigger(), detail = 0) {
  // Browsers dispatch detail=0 for keyboard activation, detail=1 for a pointer click.
  act(() => button.dispatchEvent(new MouseEvent("click", { bubbles: true, detail })));
}

describe("desktop master menu activation", () => {
  it("keeps a hover-opened menu open when its trigger is clicked", () => {
    const button = trigger();
    hover(button);
    act(() => button.focus());
    expect(button.getAttribute("aria-expanded")).toBe("true");
    click(button, 1);
    expect(button.getAttribute("aria-expanded")).toBe("true");
    expect(panel()?.querySelector('a[href="/products"]')).not.toBeNull();
  });

  it("opens on keyboard activation and closes on the next activation", () => {
    const button = trigger();
    act(() => button.focus());
    expect(button.getAttribute("aria-expanded")).toBe("false");
    click(button);
    expect(button.getAttribute("aria-expanded")).toBe("true");
    click(button);
    expect(button.getAttribute("aria-expanded")).toBe("false");
    expect(panel()).toBeNull();
  });

  it("keeps Escape closed while restoring focus from a menu link", () => {
    const button = trigger();
    click(button);
    act(() => panel()!.querySelector<HTMLAnchorElement>("a")!.focus());
    act(() => document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
    expect(document.activeElement).toBe(button);
    expect(button.getAttribute("aria-expanded")).toBe("false");
    expect(panel()).toBeNull();
  });

  it("cancels a pending pointer-leave timer when the trigger is activated", () => {
    const button = trigger();
    hover(button);
    act(() => button.dispatchEvent(new MouseEvent("mouseout", { bubbles: true, relatedTarget: document.body })));
    click(button, 1);
    act(() => vi.advanceTimersByTime(200));
    expect(button.getAttribute("aria-expanded")).toBe("true");
    act(() => button.dispatchEvent(new MouseEvent("mouseout", { bubbles: true, relatedTarget: document.body })));
    act(() => vi.advanceTimersByTime(150));
    expect(panel()).toBeNull();
  });

  it("can switch to another group and dismiss it with an outside click", () => {
    hover();
    const next = trigger("Evidence");
    hover(next);
    expect(panel()).toBeNull();
    expect(next.getAttribute("aria-expanded")).toBe("true");
    act(() => document.body.dispatchEvent(new MouseEvent("mousedown", { bubbles: true })));
    expect(next.getAttribute("aria-expanded")).toBe("false");
  });
});
