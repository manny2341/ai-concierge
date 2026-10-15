/**
 * @vitest-environment jsdom
 *
 * Behavioural tests for the embeddable widget.
 *
 * widget.js runs on other companies' websites, where we get no error reports
 * and no second chance — so the things that would silently break an embed are
 * pinned here: style isolation, not starting a chat session for visitors who
 * never click, honouring only our own postMessages, and not stacking launchers
 * when the snippet is pasted twice.
 *
 * The script is an IIFE reading document.currentScript, so each test injects it
 * the way a real page would rather than importing it.
 */

import { readFileSync } from "node:fs";
import { join } from "node:path";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const SOURCE = readFileSync(join(__dirname, "..", "public", "widget.js"), "utf8");
const APP_ORIGIN = "https://app.example.com";

function load(attrs: Record<string, string> = {}): HTMLScriptElement {
  const script = document.createElement("script");
  script.src = `${APP_ORIGIN}/widget.js`;
  for (const [k, v] of Object.entries(attrs)) script.setAttribute(k, v);
  document.head.appendChild(script);

  // jsdom does not execute injected scripts, and document.currentScript is
  // read-only, so stand it up explicitly and run the source.
  Object.defineProperty(document, "currentScript", { value: script, configurable: true });
  new Function(SOURCE)();
  return script;
}

function host(): HTMLElement | null {
  return document.getElementById("ai-concierge-widget");
}

function shadow(): ShadowRoot {
  const el = host();
  if (!el?.shadowRoot) throw new Error("widget did not mount a shadow root");
  return el.shadowRoot;
}

const launcher = () => shadow().querySelector("button.launcher") as HTMLButtonElement;
const panel = () => shadow().querySelector(".panel") as HTMLElement;
const iframe = () => shadow().querySelector("iframe") as HTMLIFrameElement | null;

beforeEach(() => {
  document.head.innerHTML = "";
  document.body.innerHTML = "";
  delete (window as never as Record<string, unknown>).__aiConciergeWidgetLoaded;
  delete (window as never as Record<string, unknown>).AIConcierge;
  vi.spyOn(console, "error").mockImplementation(() => {});
  window.localStorage.clear();
  Object.defineProperty(window.navigator, "sendBeacon", {
    value: vi.fn(() => true),
    configurable: true,
  });
  // jsdom lacks rAF timing guarantees; run callbacks immediately.
  vi.stubGlobal("requestAnimationFrame", (cb: FrameRequestCallback) => {
    cb(0);
    return 0;
  });
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("mounting", () => {
  it("renders into a shadow root so host page CSS cannot reach it", () => {
    load({ "data-tenant": "steady-manor" });
    expect(host()).not.toBeNull();
    expect(host()!.shadowRoot).not.toBeNull();
    expect(launcher()).toBeTruthy();
  });

  it("refuses to start without a tenant rather than loading a broken frame", () => {
    load({});
    expect(host()).toBeNull();
    expect(console.error).toHaveBeenCalled();
  });

  it("ignores a second copy of the snippet instead of stacking launchers", () => {
    load({ "data-tenant": "steady-manor" });
    load({ "data-tenant": "steady-manor" });
    expect(document.querySelectorAll("#ai-concierge-widget")).toHaveLength(1);
  });

  it("reports the website origin so the dashboard can verify installation", () => {
    load({ "data-tenant": "steady-manor" });

    expect(window.navigator.sendBeacon).toHaveBeenCalledWith(
      `${APP_ORIGIN}/api/v1/tenants/widget-installations`,
      JSON.stringify({ tenant_slug: "steady-manor", version: "1" }),
    );
  });

  it("does not report the same installation more than once per day", () => {
    load({ "data-tenant": "steady-manor" });
    document.getElementById("ai-concierge-widget")?.remove();
    delete (window as never as Record<string, unknown>).__aiConciergeWidgetLoaded;
    load({ "data-tenant": "steady-manor" });

    expect(window.navigator.sendBeacon).toHaveBeenCalledTimes(1);
  });
});

describe("the iframe", () => {
  it("is not created until the visitor opens the widget", () => {
    // An eager iframe would open a chat session for every pageview, inflating
    // conversation counts and burning a session per visitor who never clicks.
    load({ "data-tenant": "steady-manor" });
    expect(iframe()).toBeNull();

    launcher().click();
    expect(iframe()).not.toBeNull();
  });

  it("points at the tenant's embed URL on the script's own origin", () => {
    load({ "data-tenant": "steady-manor" });
    launcher().click();
    expect(iframe()!.src).toBe(`${APP_ORIGIN}/c/steady-manor?embed=1`);
  });

  it("encodes the tenant slug", () => {
    load({ "data-tenant": "a b/c" });
    launcher().click();
    expect(iframe()!.src).toBe(`${APP_ORIGIN}/c/a%20b%2Fc?embed=1`);
  });

  it("honours an explicit data-origin for split deployments", () => {
    load({ "data-tenant": "t", "data-origin": "https://chat.hotel.com/" });
    launcher().click();
    expect(iframe()!.src).toBe("https://chat.hotel.com/c/t?embed=1");
  });

  it("is reused across open and close rather than reloading the conversation", () => {
    load({ "data-tenant": "steady-manor" });
    launcher().click();
    const first = iframe();
    launcher().click();
    launcher().click();
    expect(iframe()).toBe(first);
  });
});

describe("open and close", () => {
  it("toggles and keeps aria-expanded truthful", () => {
    load({ "data-tenant": "steady-manor" });
    expect(launcher().getAttribute("aria-expanded")).toBe("false");
    expect(panel().hidden).toBe(true);

    launcher().click();
    expect(launcher().getAttribute("aria-expanded")).toBe("true");
    expect(panel().hidden).toBe(false);

    launcher().click();
    expect(launcher().getAttribute("aria-expanded")).toBe("false");
  });

  it("closes on Escape", () => {
    load({ "data-tenant": "steady-manor" });
    launcher().click();
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    expect(launcher().getAttribute("aria-expanded")).toBe("false");
  });

  it("exposes a programmatic API for a tenant's own chat link", () => {
    load({ "data-tenant": "steady-manor" });
    const api = (window as never as Record<string, Record<string, () => unknown>>).AIConcierge;

    expect(api.isOpen()).toBe(false);
    api.open();
    expect(api.isOpen()).toBe(true);
    api.close();
    expect(api.isOpen()).toBe(false);
    api.toggle();
    expect(api.isOpen()).toBe(true);
  });
});

describe("postMessage handling", () => {
  it("closes when the embedded page asks", () => {
    load({ "data-tenant": "steady-manor" });
    launcher().click();

    window.dispatchEvent(
      new MessageEvent("message", {
        data: { type: "ai-concierge:close" },
        origin: APP_ORIGIN,
      }),
    );
    expect(launcher().getAttribute("aria-expanded")).toBe("false");
  });

  it("ignores messages from any other origin", () => {
    // Any page on the internet can postMessage into this window, so the origin
    // check is the only thing stopping a host page from driving the widget.
    load({ "data-tenant": "steady-manor" });
    launcher().click();

    window.dispatchEvent(
      new MessageEvent("message", {
        data: { type: "ai-concierge:close" },
        origin: "https://evil.example.com",
      }),
    );
    expect(launcher().getAttribute("aria-expanded")).toBe("true");
  });

  it("ignores malformed payloads without throwing", () => {
    load({ "data-tenant": "steady-manor" });
    expect(() => {
      window.dispatchEvent(new MessageEvent("message", { data: null, origin: APP_ORIGIN }));
      window.dispatchEvent(new MessageEvent("message", { data: "close", origin: APP_ORIGIN }));
    }).not.toThrow();
  });
});

describe("configuration", () => {
  it("shows a greeting bubble that also opens the widget", () => {
    load({ "data-tenant": "t", "data-greeting": "Need a room?" });
    const bubble = shadow().querySelector(".bubble") as HTMLElement;
    expect(bubble.textContent).toBe("Need a room?");

    bubble.click();
    expect(launcher().getAttribute("aria-expanded")).toBe("true");
  });

  it("omits the bubble when no greeting is configured", () => {
    load({ "data-tenant": "t" });
    expect(shadow().querySelector(".bubble")).toBeNull();
  });

  it("uses the configured label for the accessible name", () => {
    load({ "data-tenant": "t", "data-label": "Ask the concierge" });
    expect(launcher().getAttribute("aria-label")).toBe("Ask the concierge");
  });

  it("applies the configured colour and side", () => {
    load({ "data-tenant": "t", "data-color": "rgb(1, 2, 3)", "data-position": "left" });
    const css = shadow().querySelector("style")!.textContent!;
    expect(css).toContain("rgb(1, 2, 3)");
    expect(css).toContain("left: 20px");
  });
});
