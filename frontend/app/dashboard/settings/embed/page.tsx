import { apiFetch, type TenantJson } from "@/lib/api";
import { readSession } from "@/lib/session";
import { redirect } from "next/navigation";
import { Snippet } from "./snippet";

export const dynamic = "force-dynamic";

export default async function EmbedSettingsPage() {
  const session = await readSession();
  if (!session) redirect("/login");

  const tenant = await apiFetch<TenantJson>("/tenants/current", { token: session.token });

  // NEXT_PUBLIC_APP_URL is what tenants paste into their own site, so it must be
  // the public address of this app, not an internal one.
  const appUrl = (process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3001").replace(/\/+$/, "");

  const basic = `<script src="${appUrl}/widget.js"
        data-tenant="${tenant.slug}" defer></script>`;

  const configured = `<script src="${appUrl}/widget.js"
        data-tenant="${tenant.slug}"
        data-greeting="Looking for a room? Ask me anything."
        data-label="Chat with ${tenant.name}"
        data-color="#111827"
        data-position="right"
        defer></script>`;

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Embed the assistant</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Paste one line into your website and guests get the concierge in the corner of
          every page. It works on any site — no framework required.
        </p>
      </header>

      <section className="space-y-3 rounded-xl border border-border bg-background p-5">
        <h2 className="text-sm font-semibold">1. Add the script</h2>
        <p className="text-sm text-muted-foreground">
          Put this just before the closing <code className="font-mono">&lt;/body&gt;</code> tag.
        </p>
        <Snippet code={basic} />
      </section>

      <section className="space-y-3 rounded-xl border border-border bg-background p-5">
        <h2 className="text-sm font-semibold">2. Optional — customise it</h2>
        <p className="text-sm text-muted-foreground">
          Every attribute below is optional.
        </p>
        <Snippet code={configured} />
        <dl className="grid gap-2 pt-2 text-sm sm:grid-cols-[auto_1fr] sm:gap-x-4">
          <dt className="font-mono text-xs">data-greeting</dt>
          <dd className="text-muted-foreground">Message shown above the button.</dd>
          <dt className="font-mono text-xs">data-label</dt>
          <dd className="text-muted-foreground">Button tooltip and screen-reader name.</dd>
          <dt className="font-mono text-xs">data-color</dt>
          <dd className="text-muted-foreground">Button colour — any CSS colour.</dd>
          <dt className="font-mono text-xs">data-position</dt>
          <dd className="text-muted-foreground">
            <code className="font-mono">right</code> (default) or{" "}
            <code className="font-mono">left</code>.
          </dd>
          <dt className="font-mono text-xs">data-auto-open</dt>
          <dd className="text-muted-foreground">
            <code className="font-mono">true</code> opens it on load. Ignored on phones.
          </dd>
        </dl>
      </section>

      <section className="space-y-3 rounded-xl border border-border bg-background p-5">
        <h2 className="text-sm font-semibold">3. Open it from your own link</h2>
        <p className="text-sm text-muted-foreground">
          If you would rather use your own button, the widget exposes a small API.
        </p>
        <Snippet code={`<a href="#" onclick="AIConcierge.open(); return false">Chat with us</a>`} />
      </section>

      <section className="space-y-2 rounded-xl border border-border bg-background p-5">
        <h2 className="text-sm font-semibold">Direct link</h2>
        <p className="text-sm text-muted-foreground">
          No website? Share this link directly — by email, QR code or social.
        </p>
        <Snippet code={`${appUrl}/c/${tenant.slug}`} />
      </section>
    </div>
  );
}
