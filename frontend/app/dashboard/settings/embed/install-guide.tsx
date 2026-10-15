"use client";

import {
  Check,
  CheckCircle2,
  ChevronRight,
  Circle,
  Code2,
  Download,
  ExternalLink,
  Globe2,
  Link2,
  Loader2,
  MessageCircle,
  RefreshCw,
  Smartphone,
  TriangleAlert,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition, type ReactNode } from "react";

import type { WidgetInstallationJson } from "@/lib/api";

import { Snippet } from "./snippet";

type Platform = "html" | "wordpress" | "shopify" | "squarespace" | "wix" | "webflow" | "next";

const PLATFORMS: Array<{ id: Platform; label: string }> = [
  { id: "html", label: "Any website" },
  { id: "wordpress", label: "WordPress" },
  { id: "shopify", label: "Shopify" },
  { id: "squarespace", label: "Squarespace" },
  { id: "wix", label: "Wix" },
  { id: "webflow", label: "Webflow" },
  { id: "next", label: "React / Next.js" },
];

const STEPS: Record<Platform, string[]> = {
  html: [
    "Open the shared footer, global code or website template in your site builder.",
    "Paste the code immediately before the closing </body> tag.",
    "Save or publish, then open the public page once to verify the connection.",
  ],
  wordpress: [
    "Open the footer or custom-code area provided by your theme or code-injection plugin.",
    "Paste the code in the site-wide Footer / Body end section.",
    "Save, clear any page cache, and visit your public homepage once.",
  ],
  shopify: [
    "Go to Online Store → Themes, open the theme menu, then choose Edit code.",
    "Open layout/theme.liquid and paste the code immediately before </body>.",
    "Save the file and open your storefront in a new tab.",
  ],
  squarespace: [
    "Open Settings → Developer Tools → Code Injection.",
    "Paste the code into the Footer field so it appears on every page.",
    "Save, then open your public site once. Code Injection availability depends on your Squarespace plan.",
  ],
  wix: [
    "Open your site dashboard, then Settings → Custom Code → Add Custom Code.",
    "Paste the code, select All pages and place it at Body - end.",
    "Apply and publish, then visit the live site once.",
  ],
  webflow: [
    "Open Site settings → Custom code.",
    "Paste the code in Footer code, before the closing body tag.",
    "Save and publish to your live domain, then open the page once.",
  ],
  next: [
    "Import Next.js Script in your root app/layout.tsx or pages/_app.tsx.",
    "Add the component below inside the shared layout so it loads on every page.",
    "Deploy the site and visit the production page once to verify it.",
  ],
};

const LAST_SEEN_FORMAT = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "UTC",
});

function formatLastSeen(value: string): string {
  return LAST_SEEN_FORMAT.format(new Date(value)) + " UTC";
}

export function InstallGuide({
  tenantName,
  directLink,
  qrCode,
  basicSnippet,
  configuredSnippet,
  nextSnippet,
  installations,
}: {
  tenantName: string;
  directLink: string;
  qrCode: string;
  basicSnippet: string;
  configuredSnippet: string;
  nextSnippet: string;
  installations: WidgetInstallationJson[];
}) {
  const router = useRouter();
  const [platform, setPlatform] = useState<Platform>("html");
  const [customise, setCustomise] = useState(false);
  const [isRefreshing, startRefresh] = useTransition();
  const selected = PLATFORMS.find((item) => item.id === platform) ?? PLATFORMS[0];
  const connected = installations.length > 0;
  const code = platform === "next" ? nextSnippet : customise ? configuredSnippet : basicSnippet;
  const latest = installations[0];
  const installLabel = connected
    ? `${installations.length} connected ${installations.length === 1 ? "site" : "sites"}`
    : "Waiting for a site";

  return (
    <div className="mx-auto max-w-5xl space-y-8 pb-16">
      <header className="overflow-hidden rounded-3xl border border-border bg-[linear-gradient(135deg,#f5f2e9_0%,#fff_52%,#eee9df_100%)] p-6 text-slate-950 shadow-sm sm:p-9">
        <div className="grid gap-8 lg:grid-cols-[1fr_300px] lg:items-end">
          <div>
            <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-black/10 bg-white/70 px-3 py-1.5 text-xs font-medium backdrop-blur">
              <Code2 className="h-3.5 w-3.5" /> Website integration
            </div>
            <h1 className="max-w-2xl text-3xl font-semibold tracking-[-0.04em] sm:text-4xl">
              Put {tenantName}&apos;s concierge wherever guests find you.
            </h1>
            <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-600 sm:text-base">
              Add the floating assistant to any website, or share a direct guest link when you do
              not control the website code.
            </p>
          </div>
          <div className="rounded-2xl border border-black/10 bg-white/75 p-4 backdrop-blur">
            <div className="flex items-center gap-3">
              <span
                className={`grid h-10 w-10 place-items-center rounded-full ${connected ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-700"}`}
              >
                {connected ? <CheckCircle2 className="h-5 w-5" /> : <Circle className="h-5 w-5" />}
              </span>
              <div className="min-w-0">
                <p className="text-xs font-medium uppercase tracking-[0.15em] text-slate-500">
                  Installation status
                </p>
                <p className="truncate text-sm font-semibold">{installLabel}</p>
              </div>
            </div>
            {latest ? (
              <p className="mt-3 truncate text-xs text-slate-500">
                Latest: {latest.origin} · {formatLastSeen(latest.last_seen)}
              </p>
            ) : null}
          </div>
        </div>
      </header>

      <section className="rounded-2xl border border-border bg-background p-5 sm:p-7">
        <StepHeading number="1" title="Choose your website platform">
          The assistant is the same everywhere; only the place you paste it changes.
        </StepHeading>
        <div className="mt-5 flex flex-wrap gap-2" role="tablist" aria-label="Website platform">
          {PLATFORMS.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={platform === item.id}
              onClick={() => setPlatform(item.id)}
              className={`rounded-full border px-3.5 py-2 text-sm transition-colors ${platform === item.id ? "border-foreground bg-foreground text-background" : "border-border bg-background hover:bg-secondary"}`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </section>

      <section className="rounded-2xl border border-border bg-background p-5 sm:p-7">
        <StepHeading number="2" title={`Install on ${selected.label}`}>
          This code is already connected to your workspace.
        </StepHeading>

        <ol className="mt-6 grid gap-3 lg:grid-cols-3">
          {STEPS[platform].map((step, index) => (
            <li key={step} className="flex gap-3 rounded-xl bg-secondary/45 p-4 text-sm leading-6">
              <Check className="mt-1 h-4 w-4 shrink-0 text-emerald-600" />
              <span>
                <strong className="font-medium">{index + 1}.</strong> {step}
              </span>
            </li>
          ))}
        </ol>

        {platform !== "next" ? (
          <label className="mt-5 inline-flex cursor-pointer items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={customise}
              onChange={(event) => setCustomise(event.target.checked)}
              className="h-4 w-4 rounded border-border"
            />
            Include greeting, colour and position options
          </label>
        ) : null}
        <div className="mt-3">
          <Snippet code={code} />
        </div>
        <details className="mt-4 rounded-xl border border-border p-4 text-sm">
          <summary className="cursor-pointer font-medium">Available customisation options</summary>
          <div className="mt-4 grid gap-3 text-muted-foreground sm:grid-cols-2">
            <p>
              <code className="text-foreground">data-greeting</code>
              <br />
              Message above the chat button.
            </p>
            <p>
              <code className="text-foreground">data-label</code>
              <br />
              Button tooltip and accessible name.
            </p>
            <p>
              <code className="text-foreground">data-color</code>
              <br />
              Any valid CSS colour.
            </p>
            <p>
              <code className="text-foreground">data-position</code>
              <br />
              <code>right</code> or <code>left</code>.
            </p>
          </div>
        </details>
      </section>

      <section className="rounded-2xl border border-border bg-background p-5 sm:p-7">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <StepHeading number="3" title="Verify the live installation">
            Publish the site and visit the public page. The status usually appears within a few
            seconds.
          </StepHeading>
          <button
            type="button"
            onClick={() => startRefresh(() => router.refresh())}
            disabled={isRefreshing}
            className="inline-flex items-center gap-2 rounded-full border border-border px-4 py-2 text-sm font-medium hover:bg-secondary disabled:opacity-60"
          >
            {isRefreshing ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <RefreshCw className="h-4 w-4" />
            )}
            Refresh status
          </button>
        </div>

        {connected ? (
          <div className="mt-6 grid gap-3 sm:grid-cols-2">
            {installations.map((item) => (
              <a
                key={item.origin}
                href={item.origin}
                target="_blank"
                rel="noreferrer"
                className="group flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50/70 p-4"
              >
                <span className="min-w-0">
                  <span className="flex items-center gap-2 text-sm font-medium text-emerald-900">
                    <CheckCircle2 className="h-4 w-4" /> Connected
                  </span>
                  <span className="mt-1 block truncate text-sm text-emerald-800/75">
                    {item.origin}
                  </span>
                  <span className="mt-1 block text-xs text-emerald-800/60">
                    Last seen {formatLastSeen(item.last_seen)}
                  </span>
                </span>
                <ExternalLink className="h-4 w-4 shrink-0 text-emerald-700 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
              </a>
            ))}
          </div>
        ) : (
          <div className="mt-6 flex gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
            <TriangleAlert className="mt-0.5 h-5 w-5 shrink-0" />
            <div>
              <p className="font-medium">No live installation detected yet</p>
              <p className="mt-1 leading-6 text-amber-900/75">
                Confirm the site is published, open the public URL rather than its editor preview,
                and check that cookie or security tools are not blocking the widget script.
              </p>
            </div>
          </div>
        )}

        <details className="mt-4 rounded-xl border border-border p-4 text-sm">
          <summary className="cursor-pointer font-medium">Troubleshooting checklist</summary>
          <ul className="mt-4 space-y-2 text-muted-foreground">
            <CheckItem>
              The script appears once, ideally just before <code>&lt;/body&gt;</code>.
            </CheckItem>
            <CheckItem>
              <code>data-tenant</code> has not been edited or removed.
            </CheckItem>
            <CheckItem>
              Your Content Security Policy allows the AI Concierge script and frame domain.
            </CheckItem>
            <CheckItem>
              The change is published to the public site and any site cache was cleared.
            </CheckItem>
          </ul>
        </details>
      </section>

      <section className="grid gap-5 lg:grid-cols-[1fr_300px]">
        <div className="rounded-2xl border border-border bg-background p-5 sm:p-7">
          <div className="flex items-center gap-3">
            <Link2 className="h-5 w-5" />
            <h2 className="text-lg font-semibold tracking-tight">Share directly with guests</h2>
          </div>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">
            Use the link in email, WhatsApp, social profiles or a booking confirmation. Guests do
            not need an account.
          </p>
          <div className="mt-5">
            <Snippet code={directLink} />
          </div>
          <div className="mt-5 rounded-xl bg-secondary/45 p-4">
            <p className="text-sm font-medium">Open the assistant from your own button</p>
            <p className="mt-1 text-xs leading-5 text-muted-foreground">
              After installing the widget, any link or button on the same page can open it.
            </p>
            <div className="mt-3">
              <Snippet code={'<button onclick="AIConcierge.open()">Ask our concierge</button>'} />
            </div>
          </div>
        </div>

        <div className="rounded-2xl border border-border bg-background p-5 text-center sm:p-7">
          <div className="mx-auto grid h-10 w-10 place-items-center rounded-full bg-secondary">
            <Smartphone className="h-5 w-5" />
          </div>
          <h2 className="mt-3 font-semibold">Guest QR code</h2>
          <p className="mt-1 text-xs leading-5 text-muted-foreground">
            Print it at reception or add it to welcome material.
          </p>
          {/* A data URL is intentional: the QR is generated locally on our server. */}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={qrCode}
            alt={`QR code for ${tenantName}'s guest concierge`}
            className="mx-auto mt-4 h-48 w-48 rounded-xl border border-border"
          />
          <a
            href={qrCode}
            download={`${tenantName.toLowerCase().replace(/[^a-z0-9]+/g, "-")}-concierge-qr.png`}
            className="mt-4 inline-flex items-center gap-2 rounded-full border border-border px-4 py-2 text-sm font-medium hover:bg-secondary"
          >
            <Download className="h-4 w-4" /> Download QR
          </a>
        </div>
      </section>

      <footer className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-foreground px-5 py-4 text-background sm:px-7">
        <span className="flex items-center gap-2 text-sm">
          <Globe2 className="h-4 w-4" /> Works on any public website
        </span>
        <span className="flex items-center gap-2 text-xs text-background/65">
          <MessageCircle className="h-4 w-4" /> Native app-store plugins are a future release; the
          supported code install works today.
        </span>
      </footer>
    </div>
  );
}

function StepHeading({
  number,
  title,
  children,
}: {
  number: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="flex items-start gap-4">
      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-foreground text-sm font-semibold text-background">
        {number}
      </span>
      <div className="min-w-0 flex-1">
        <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
        <p className="mt-1 text-sm text-muted-foreground">{children}</p>
      </div>
    </div>
  );
}

function CheckItem({ children }: { children: ReactNode }) {
  return (
    <li className="flex gap-2">
      <ChevronRight className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{children}</span>
    </li>
  );
}
