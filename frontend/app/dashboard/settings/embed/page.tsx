import QRCode from "qrcode";
import { redirect } from "next/navigation";

import { apiFetch, type TenantJson, type WidgetInstallationJson } from "@/lib/api";
import { readSession } from "@/lib/session";

import { InstallGuide } from "./install-guide";

export const dynamic = "force-dynamic";

export default async function EmbedSettingsPage() {
  const session = await readSession();
  if (!session) redirect("/login");

  const [tenant, installations] = await Promise.all([
    apiFetch<TenantJson>("/tenants/current", { token: session.token }),
    apiFetch<WidgetInstallationJson[]>("/tenants/current/widget-installations", {
      token: session.token,
    }).catch(() => []),
  ]);

  const appUrl = (process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3001").replace(/\/+$/, "");
  const directLink = `${appUrl}/c/${tenant.slug}`;
  const qrCode = await QRCode.toDataURL(directLink, {
    width: 256,
    margin: 2,
    color: { dark: "#111827", light: "#ffffff" },
  });

  const basicSnippet = `<script src="${appUrl}/widget.js"
  data-tenant="${tenant.slug}"
  defer></script>`;

  const configuredSnippet = `<script src="${appUrl}/widget.js"
  data-tenant="${tenant.slug}"
  data-greeting="Looking for a room? Ask me anything."
  data-label="Chat with ${tenant.name}"
  data-color="#111827"
  data-position="right"
  defer></script>`;

  const nextSnippet = `import Script from "next/script";

<Script
  src="${appUrl}/widget.js"
  data-tenant="${tenant.slug}"
  data-greeting="Looking for a room? Ask me anything."
  strategy="afterInteractive"
/>`;

  return (
    <InstallGuide
      tenantName={tenant.name}
      directLink={directLink}
      qrCode={qrCode}
      basicSnippet={basicSnippet}
      configuredSnippet={configuredSnippet}
      nextSnippet={nextSnippet}
      installations={installations}
    />
  );
}
