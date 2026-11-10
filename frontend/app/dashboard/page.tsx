import type { ReactNode } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowUpRight,
  Bot,
  Building2,
  CalendarCheck,
  Check,
  MessageSquareText,
  Sparkles,
  UserRoundCheck,
} from "lucide-react";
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

  const totalRooms = properties.reduce((sum, property) => sum + property.room_count, 0);
  const maxFunnel = Math.max(1, ...analytics.funnel.map((stage) => stage.count));
  const usage = analytics.llm_usage;
  const usagePercent = usage?.token_cap
    ? Math.min(100, (usage.tokens_used / usage.token_cap) * 100)
    : 0;

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="mb-3 flex flex-wrap items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
            <span>Workspace overview</span>
            <span aria-hidden="true">·</span>
            <span>{tenant.plan} plan</span>
          </div>
          <h1 className="text-3xl font-semibold tracking-[-0.035em] sm:text-4xl">
            Good to see you, {tenant.name}.
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">
            See what guests need, what the concierge recommended, and where your team should step in
            next.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a
            href={`/c/${tenant.slug}`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-border bg-background px-4 text-sm font-medium hover:bg-secondary"
          >
            Test guest concierge
            <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
          </a>
          <Link
            href="/dashboard/properties/new"
            className="inline-flex min-h-11 items-center rounded-xl bg-foreground px-4 text-sm font-medium text-background hover:opacity-90"
          >
            Add property
          </Link>
        </div>
      </header>

      {analytics.human_handoffs_pending > 0 ? (
        <Link
          href="/dashboard/conversations"
          className="flex items-center justify-between gap-4 rounded-2xl border border-[#b77732]/30 bg-[#fff5e8] p-4 transition-colors hover:border-[#b77732]/60"
        >
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-[#b77732] text-white">
              <AlertCircle className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <p className="text-sm font-semibold">
                {analytics.human_handoffs_pending} guest
                {analytics.human_handoffs_pending === 1 ? " is" : "s are"} waiting for a person
              </p>
              <p className="text-xs text-black/55">Open the conversations queue and follow up.</p>
            </div>
          </div>
          <ArrowUpRight className="h-5 w-5 shrink-0" aria-hidden="true" />
        </Link>
      ) : null}

      <section className="grid gap-3 md:grid-cols-2 xl:grid-cols-4" aria-label="Key metrics">
        <MetricCard
          icon={<MessageSquareText className="h-4 w-4" aria-hidden="true" />}
          label="New conversations"
          value={analytics.conversations_last_7d.toString()}
          context={`${analytics.conversations.toLocaleString()} total`}
          href="/dashboard/conversations"
        />
        <MetricCard
          icon={<Sparkles className="h-4 w-4" aria-hidden="true" />}
          label="Rooms recommended"
          value={analytics.recommendations.toLocaleString()}
          context={
            analytics.avg_recommendation_score == null
              ? "No average fit yet"
              : `${analytics.avg_recommendation_score.toFixed(1)}% average fit`
          }
          href="/dashboard/analytics"
        />
        <MetricCard
          icon={<CalendarCheck className="h-4 w-4" aria-hidden="true" />}
          label="Viewing request rate"
          value={`${analytics.viewing_request_rate.toFixed(1)}%`}
          context={`${analytics.viewings_total} requests recorded`}
          href="/dashboard/viewings"
        />
        <MetricCard
          icon={<UserRoundCheck className="h-4 w-4" aria-hidden="true" />}
          label="Human replies waiting"
          value={analytics.human_handoffs_pending.toString()}
          context={`${analytics.human_handoffs_total} requested in total`}
          href="/dashboard/conversations"
          attention={analytics.human_handoffs_pending > 0}
        />
      </section>

      <section className="grid gap-4 lg:grid-cols-[1.3fr_0.7fr]">
        <div className="rounded-[1.5rem] border border-border bg-background p-5 sm:p-6">
          <div className="mb-6 flex items-start justify-between gap-4">
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-muted-foreground">
                Guest journey
              </p>
              <h2 className="mt-2 text-xl font-semibold tracking-tight">
                From question to viewing
              </h2>
            </div>
            <Link
              href="/dashboard/analytics"
              className="inline-flex items-center gap-1 text-xs font-medium underline underline-offset-4"
            >
              Full analytics <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>

          {analytics.funnel.length > 0 ? (
            <div className="space-y-4">
              {analytics.funnel.map((stage, index) => (
                <div key={stage.label}>
                  <div className="mb-1.5 flex items-center justify-between gap-3 text-xs">
                    <span className="flex items-center gap-2">
                      <span className="grid h-5 w-5 place-items-center rounded-full bg-[#f3eedf] text-[9px] font-semibold text-black/55">
                        {index + 1}
                      </span>
                      {stage.label}
                    </span>
                    <span className="font-semibold tabular-nums">{stage.count}</span>
                  </div>
                  <div className="h-2.5 overflow-hidden rounded-full bg-secondary">
                    <div
                      className="h-full rounded-full bg-[#74806d]"
                      style={{ width: `${(stage.count / maxFunnel) * 100}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState>Journey data will appear after the first guest conversation.</EmptyState>
          )}

          <div className="mt-6 grid gap-2 border-t border-border pt-5 sm:grid-cols-3">
            <SmallMetric
              label="Viewing confirmations"
              value={`${analytics.viewing_confirmation_rate.toFixed(1)}%`}
            />
            <SmallMetric
              label="Confirmed viewings"
              value={analytics.viewings_confirmed.toString()}
            />
            <SmallMetric
              label="First AI response"
              value={formatDuration(analytics.avg_first_response_seconds)}
            />
          </div>
        </div>

        <div className="rounded-[1.5rem] bg-[#2b241f] p-5 text-white sm:p-6">
          <div className="flex items-center justify-between">
            <span className="grid h-10 w-10 place-items-center rounded-full bg-white/10">
              <Building2 className="h-5 w-5" aria-hidden="true" />
            </span>
            <Link
              href="/dashboard/properties"
              className="text-xs text-white/70 underline underline-offset-4 hover:text-white"
            >
              Manage inventory
            </Link>
          </div>
          <p className="mt-7 text-[10px] font-semibold uppercase tracking-[0.15em] text-white/45">
            Live inventory
          </p>
          <div className="mt-3 flex items-end gap-6">
            <div>
              <p className="text-4xl font-semibold tabular-nums">{properties.length}</p>
              <p className="mt-1 text-xs text-white/55">Properties</p>
            </div>
            <div className="h-11 w-px bg-white/15" />
            <div>
              <p className="text-4xl font-semibold tabular-nums">{totalRooms}</p>
              <p className="mt-1 text-xs text-white/55">Rooms</p>
            </div>
          </div>
          <p className="mt-8 text-sm leading-6 text-white/65">
            Accurate recommendations start with current room prices, facilities, photos, and
            availability.
          </p>
        </div>
      </section>

      <section className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-[1.5rem] border border-border bg-background p-5 sm:p-6">
          <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-muted-foreground">
            Workspace readiness
          </p>
          <h2 className="mt-2 text-xl font-semibold tracking-tight">
            Build a trustworthy concierge
          </h2>
          <div className="mt-5 space-y-2">
            <SetupLink
              href="/dashboard/properties/new"
              title="Add live property and room details"
              complete={properties.length > 0 && totalRooms > 0}
            />
            <SetupLink
              href="/dashboard/properties"
              title="Upload policies and guest information"
              complete={false}
            />
            <SetupLink
              href="/dashboard/team"
              title="Invite the team who handles enquiries"
              complete={false}
            />
            <SetupLink
              href="/dashboard/settings/embed"
              title="Install the concierge on your website"
              complete={false}
            />
          </div>
        </div>

        <div className="rounded-[1.5rem] border border-border bg-background p-5 sm:p-6">
          <div className="flex items-center justify-between gap-4">
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-muted-foreground">
                AI status
              </p>
              <h2 className="mt-2 text-xl font-semibold tracking-tight">Monthly usage</h2>
            </div>
            <span
              className={`rounded-full px-2.5 py-1 text-[10px] font-semibold uppercase tracking-[0.12em] ${
                usage?.enabled === false
                  ? "bg-destructive/10 text-destructive"
                  : "bg-[#74806d]/15 text-[#586251]"
              }`}
            >
              {usage?.enabled === false ? "AI paused" : "AI active"}
            </span>
          </div>

          {usage ? (
            <div className="mt-7">
              <div className="flex items-end justify-between gap-4">
                <div>
                  <p className="text-3xl font-semibold tabular-nums">
                    {usage.tokens_used.toLocaleString()}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">tokens used this month</p>
                </div>
                <Bot className="h-8 w-8 text-[#74806d]" aria-hidden="true" />
              </div>
              {usage.token_cap > 0 ? (
                <>
                  <div
                    className="mt-5 h-2.5 overflow-hidden rounded-full bg-secondary"
                    role="progressbar"
                    aria-label="Monthly AI allowance used"
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={Math.round(usagePercent)}
                  >
                    <div
                      className="h-full rounded-full bg-[#74806d]"
                      style={{ width: `${usagePercent}%` }}
                    />
                  </div>
                  <p className="mt-2 text-right text-[10px] text-muted-foreground">
                    {usage.token_cap.toLocaleString()} token allowance
                  </p>
                </>
              ) : (
                <p className="mt-5 text-xs text-muted-foreground">No monthly cap configured.</p>
              )}
            </div>
          ) : (
            <EmptyState>Usage reporting will appear after AI conversations begin.</EmptyState>
          )}
        </div>
      </section>
    </div>
  );
}

function MetricCard({
  icon,
  label,
  value,
  context,
  href,
  attention = false,
}: {
  icon: ReactNode;
  label: string;
  value: string;
  context: string;
  href: string;
  attention?: boolean;
}) {
  return (
    <Link
      href={href}
      className={`group rounded-[1.25rem] border bg-background p-4 transition-colors ${
        attention ? "border-[#b77732]/50" : "border-border hover:border-foreground/25"
      }`}
    >
      <div className="flex items-center justify-between">
        <span className="grid h-8 w-8 place-items-center rounded-full bg-secondary text-foreground">
          {icon}
        </span>
        <ArrowUpRight
          className="h-4 w-4 text-muted-foreground transition-colors group-hover:text-foreground"
          aria-hidden="true"
        />
      </div>
      <p className="mt-5 text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 text-3xl font-semibold tabular-nums tracking-tight">{value}</p>
      <p className="mt-2 text-[11px] text-muted-foreground">{context}</p>
    </Link>
  );
}

function SmallMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-secondary/60 px-3 py-3">
      <p className="text-[10px] text-muted-foreground">{label}</p>
      <p className="mt-1 text-sm font-semibold tabular-nums">{value}</p>
    </div>
  );
}

function SetupLink({ href, title, complete }: { href: string; title: string; complete: boolean }) {
  return (
    <Link
      href={href}
      className="group flex items-center justify-between gap-3 rounded-xl border border-border px-3 py-3 hover:bg-secondary/50"
    >
      <span className="flex items-center gap-3 text-sm">
        <span
          className={`grid h-6 w-6 shrink-0 place-items-center rounded-full ${
            complete ? "bg-[#74806d] text-white" : "border border-border text-muted-foreground"
          }`}
        >
          {complete ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : null}
        </span>
        {title}
      </span>
      <ArrowUpRight
        className="h-4 w-4 text-muted-foreground transition-colors group-hover:text-foreground"
        aria-hidden="true"
      />
    </Link>
  );
}

function EmptyState({ children }: { children: ReactNode }) {
  return (
    <p className="mt-5 rounded-xl bg-secondary/60 p-4 text-sm text-muted-foreground">{children}</p>
  );
}

function formatDuration(seconds: number | null): string {
  if (seconds == null) return "—";
  if (seconds < 1) return "<1 sec";
  if (seconds < 60) return `${seconds.toFixed(1)} sec`;
  return `${(seconds / 60).toFixed(1)} min`;
}
