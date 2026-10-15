/**
 * AI Concierge embeddable widget.
 *
 *   <script src="https://app.example.com/widget.js" data-tenant="steady-manor" defer></script>
 *
 * Injects a launcher button and an iframe pointing at /c/<tenant>. Everything
 * lives in a shadow root so the host page's CSS cannot reach in and ours cannot
 * leak out — a widget that inherits a hotel's global `button { }` rules looks
 * broken, and that is the most common way embeds fail.
 *
 * No dependencies, no build step. This file is served as-is.
 *
 * Optional attributes:
 *   data-origin    override the app origin (defaults to where this script came from)
 *   data-position  "right" (default) | "left"
 *   data-color     launcher background, any CSS colour
 *   data-label     launcher aria-label / tooltip
 *   data-greeting  short line shown in the bubble above the launcher
 *   data-auto-open "true" to open on load (ignored on small screens)
 */
(function () {
  "use strict";

  var WIDGET_VERSION = "1";
  var REPORT_INTERVAL_MS = 24 * 60 * 60 * 1000;

  var SCRIPT = document.currentScript;
  if (!SCRIPT) return;

  // Guard against the snippet being pasted twice, which would stack launchers.
  if (window.__aiConciergeWidgetLoaded) return;
  window.__aiConciergeWidgetLoaded = true;

  var data = SCRIPT.dataset || {};
  var tenant = (data.tenant || "").trim();
  if (!tenant) {
    console.error("[ai-concierge] widget.js requires a data-tenant attribute");
    return;
  }

  // Default to the origin this script was served from, so a tenant only has to
  // paste one URL and never has to keep two hostnames in sync.
  var origin = (data.origin || "").replace(/\/+$/, "");
  if (!origin) {
    try {
      origin = new URL(SCRIPT.src, window.location.href).origin;
    } catch (e) {
      console.error("[ai-concierge] could not determine app origin", e);
      return;
    }
  }

  var side = data.position === "left" ? "left" : "right";
  var color = data.color || "#111827";
  var label = data.label || "Chat with us";
  var greeting = data.greeting || "";
  var frameSrc = origin + "/c/" + encodeURIComponent(tenant) + "?embed=1";

  var host = document.createElement("div");
  host.id = "ai-concierge-widget";
  // The host element itself must not take the page's box-sizing or font.
  host.style.all = "initial";
  var root = host.attachShadow ? host.attachShadow({ mode: "open" }) : null;
  if (!root) return; // very old browser — fail silently rather than render unstyled

  var style = document.createElement("style");
  style.textContent = [
    ":host { all: initial; }",
    "*, *::before, *::after { box-sizing: border-box; }",
    ".wrap {",
    "  position: fixed; bottom: 20px; " + side + ": 20px; z-index: 2147483000;",
    "  font-family: ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;",
    "  display: flex; flex-direction: column; align-items: " +
      (side === "left" ? "flex-start" : "flex-end") +
      "; gap: 10px;",
    "}",
    ".bubble {",
    "  max-width: 240px; background: #fff; color: #111827; border: 1px solid rgba(0,0,0,.08);",
    "  border-radius: 14px; padding: 10px 12px; font-size: 14px; line-height: 1.4;",
    "  box-shadow: 0 8px 24px rgba(0,0,0,.14); cursor: pointer;",
    "}",
    ".launcher {",
    "  width: 56px; height: 56px; border-radius: 999px; border: 0; cursor: pointer;",
    "  background: " + color + "; color: #fff; display: grid; place-items: center;",
    "  box-shadow: 0 8px 24px rgba(0,0,0,.22); transition: transform .18s ease;",
    "}",
    ".launcher:hover { transform: scale(1.05); }",
    ".launcher:focus-visible { outline: 3px solid #2563eb; outline-offset: 3px; }",
    ".launcher svg { width: 26px; height: 26px; display: block; }",
    ".panel {",
    "  width: min(410px, calc(100vw - 32px)); height: min(640px, calc(100vh - 120px));",
    "  background: #fff; border-radius: 16px; overflow: hidden;",
    "  box-shadow: 0 24px 60px rgba(0,0,0,.28); border: 1px solid rgba(0,0,0,.08);",
    "  opacity: 0; transform: translateY(10px) scale(.98);",
    "  transition: opacity .18s ease, transform .18s ease;",
    "}",
    ".panel.open { opacity: 1; transform: none; }",
    ".panel iframe { width: 100%; height: 100%; border: 0; display: block; }",
    // Full screen on phones: a 410px panel on a 360px viewport is unusable.
    "@media (max-width: 480px) {",
    "  .wrap { bottom: 0; " + side + ": 0; left: 0; right: 0; gap: 0; }",
    "  .panel { width: 100vw; height: 100dvh; border-radius: 0; border: 0; }",
    "  .wrap.is-open .launcher, .wrap.is-open .bubble { display: none; }",
    "  .launcher { position: fixed; bottom: 20px; " + side + ": 20px; }",
    "  .bubble { position: fixed; bottom: 86px; " + side + ": 20px; }",
    "}",
    "@media (prefers-reduced-motion: reduce) {",
    "  .launcher, .panel { transition: none; }",
    "}",
    "[hidden] { display: none !important; }",
  ].join("\n");

  var wrap = document.createElement("div");
  wrap.className = "wrap";

  var bubble = null;
  if (greeting) {
    bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = greeting;
  }

  var panel = document.createElement("div");
  panel.className = "panel";
  panel.hidden = true;

  var launcher = document.createElement("button");
  launcher.className = "launcher";
  launcher.type = "button";
  launcher.setAttribute("aria-label", label);
  launcher.setAttribute("aria-expanded", "false");
  launcher.title = label;

  var ICON_CHAT =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 9.9 9.9 0 0 1-4.2-.9L3 20.5l1.6-4.4A8.4 8.4 0 1 1 21 11.5z"/></svg>';
  var ICON_CLOSE =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
    'stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>';
  launcher.innerHTML = ICON_CHAT;

  var frame = null;
  var open = false;

  function ensureFrame() {
    // Created on first open, not on page load: an eager iframe would start a
    // chat session for every visitor who never clicks, inflating conversation
    // counts and burning a session per pageview.
    if (frame) return;
    frame = document.createElement("iframe");
    frame.src = frameSrc;
    frame.title = label;
    frame.setAttribute("allow", "clipboard-write");
    frame.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
    panel.appendChild(frame);
  }

  function setOpen(next) {
    if (next === open) return;
    open = next;
    launcher.setAttribute("aria-expanded", String(open));
    launcher.innerHTML = open ? ICON_CLOSE : ICON_CHAT;
    launcher.setAttribute("aria-label", open ? "Close chat" : label);
    wrap.classList.toggle("is-open", open);
    if (bubble) bubble.hidden = open;

    if (open) {
      ensureFrame();
      panel.hidden = false;
      // Next frame, so the transition has a start value to animate from.
      requestAnimationFrame(function () {
        panel.classList.add("open");
      });
      if (frame) frame.focus();
    } else {
      panel.classList.remove("open");
      var hide = function () {
        if (!open) panel.hidden = true;
      };
      if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        hide();
      } else {
        setTimeout(hide, 180);
      }
      launcher.focus();
    }
  }

  launcher.addEventListener("click", function () {
    setOpen(!open);
  });
  if (bubble) {
    bubble.addEventListener("click", function () {
      setOpen(true);
    });
  }

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && open) setOpen(false);
  });

  // The chat page asks to be closed from inside the frame (its own close
  // button). Only messages from our own origin are honoured — any page can
  // postMessage into this window.
  window.addEventListener("message", function (e) {
    if (e.origin !== origin) return;
    var msg = e.data;
    if (!msg || typeof msg !== "object") return;
    if (msg.type === "ai-concierge:close") setOpen(false);
    if (msg.type === "ai-concierge:open") setOpen(true);
  });

  if (bubble) wrap.appendChild(bubble);
  wrap.appendChild(panel);
  wrap.appendChild(launcher);
  root.appendChild(style);
  root.appendChild(wrap);

  function mount() {
    document.body.appendChild(host);
    reportInstallation();
    if (data.autoOpen === "true" && window.innerWidth > 480) setOpen(true);
  }
  if (document.body) mount();
  else document.addEventListener("DOMContentLoaded", mount);

  function reportInstallation() {
    // One signal per browser/site/day is enough to verify an installation and
    // avoids turning a page view into a write-heavy analytics stream.
    var key = "ai-concierge:installation:" + tenant + ":" + window.location.origin;
    var now = Date.now();
    try {
      var lastReport = Number(window.localStorage.getItem(key) || "0");
      if (now - lastReport < REPORT_INTERVAL_MS) return;
    } catch {
      // Storage can be disabled; verification should still work in that case.
    }

    var reportUrl = origin + "/api/v1/tenants/widget-installations";
    var payload = JSON.stringify({ tenant_slug: tenant, version: WIDGET_VERSION });
    var sent = false;
    if (window.navigator.sendBeacon) {
      sent = window.navigator.sendBeacon(reportUrl, payload);
    }
    if (!sent && typeof window.fetch === "function") {
      window
        .fetch(reportUrl, {
          method: "POST",
          body: payload,
          mode: "no-cors",
          keepalive: true,
          headers: { "Content-Type": "text/plain;charset=UTF-8" },
        })
        .catch(function () {});
      sent = true;
    }

    if (sent) {
      try {
        window.localStorage.setItem(key, String(now));
      } catch {
        // Reporting succeeded; unavailable storage only means a later retry.
      }
    }
  }

  // Small programmatic API for tenants who want their own "Chat" link.
  window.AIConcierge = {
    open: function () {
      setOpen(true);
    },
    close: function () {
      setOpen(false);
    },
    toggle: function () {
      setOpen(!open);
    },
    isOpen: function () {
      return open;
    },
  };
})();
