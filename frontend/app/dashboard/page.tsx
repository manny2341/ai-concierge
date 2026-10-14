import Link from "next/link";
import {
  apiFetch,
  type AnalyticsOverviewJson,
  type PropertyJson,
  type TenantJson,
} from "@/lib/api";
import { requireSession } from "@/lib/session";

export default async function DashboardHome() {
  const session = await requireSession();
  const [tenant, properties, analytics] = await Promise.all([
    apiFetch<TenantJson>("/tenants/current", { token: session.token }),
    apiFetch<PropertyJson[]>("/properties", { token: session.token }),
    apiFetch<AnalyticsOverviewJson>("/analytics/overview", { token: session.token }),
  ]);
  const totalRooms = properties.reduce((sum, p) => sum + p.room_count, 0);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Welcome to {tenant.name}</h1>
        <p className="text-sm text-muted-foreground">
          Slug: <code className="rounded bg-muted px-1 py-0.5 text-xs">{tenant.slug}</code> · Plan:{" "}
          <span className="uppercase">{tenant.plan}</span>
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <StatCard
          title="Properties"
          value={properties.length.toString()}
          href="/dashboard/properties"
          hint={properties.length === 0 ? "Add your first property" : "Manage inventory"}
        />
        <StatCard
          title="Rooms"
          value={totalRooms.toString()}
          href="/dashboard/properties"
          hint="Rooms live under a property"
        />
        <StatCard
          title="Conversations"
          value={analytics.conversations.toString()}
          href="/dashboard/conversations"
          hint={`${analytics.conversations_last_7d} in the last 7 days`}
        />
      </div>

      <div className="rounded-lg border border-border bg-background p-6">
        <h2 className="mb-2 font-semibold">Next steps</h2>
        <ol className="space-y-2 text-sm text-muted-foreground">
          <li>
            1.{" "}
            <Link href="/dashboard/properties/new" className="text-foreground underline">
              Add your first property
            </Link>
            , then add its rooms, prices and facilities.
          </li>
          <li>2. Open a property and upload house rules or FAQs to its knowledge base.</li>
          <li>
            3.{" "}
            <a
              href={`/c/${tenant.slug}`}
              target="_blank"
              rel="noreferrer"
              className="text-foreground underline"
            >
              Test the guest concierge
            </a>{" "}
            and check the conversation appears here.
          </li>
          <li>
            4.{" "}
            <Link href="/dashboard/team" className="text-foreground underline">
              Invite a teammate
            </Link>{" "}
            or install the widget from the Embed page.
          </li>
        </ol>
      </div>
    </div>
  );
}

function StatCard({
  title,
  value,
  hint,
  href,
}: {
  title: string;
  value: string;
  hint: string;
  href?: string;
}) {
  const body = (
    <div className="rounded-lg border border-border bg-background p-4">
      <div className="text-sm text-muted-foreground">{title}</div>
      <div className="mt-2 text-3xl font-semibold">{value}</div>
      <div className="mt-2 text-xs text-muted-foreground">{hint}</div>
    </div>
  );
  return href ? (
    <Link href={href} className="block hover:shadow-sm">
      {body}
    </Link>
  ) : (
    body
  );
}
