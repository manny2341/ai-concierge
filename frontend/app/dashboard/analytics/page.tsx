import { apiFetch, type AnalyticsOverviewJson } from "@/lib/api";
import { requireSession } from "@/lib/session";

export const dynamic = "force-dynamic";

export default async function AnalyticsPage() {
  const session = await requireSession();
  const overview = await apiFetch<AnalyticsOverviewJson>("/analytics/overview", {
    token: session.token,
  });

  const maxDaily = Math.max(1, ...overview.daily.map((d) => d.count));
  const maxFunnel = Math.max(1, ...overview.funnel.map((f) => f.count));
  const usage = overview.llm_usage;
  const usagePercent = usage?.token_cap
    ? Math.min(100, (usage.tokens_used / usage.token_cap) * 100)
    : 0;

  return (
    <div className="mx-auto max-w-6xl space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Analytics</h1>
          <p className="text-sm text-muted-foreground">
            Live counters across chats, recommendations, and viewings for this workspace.
          </p>
        </div>
        <a
          href="/dashboard/analytics/pilot-report"
          className="inline-flex h-10 items-center rounded-md border border-border bg-background px-4 text-sm font-medium hover:bg-secondary"
        >
          Download pilot report
        </a>
      </div>

      <section className="grid gap-3 md:grid-cols-4">
        <StatCard
          label="Conversations"
          value={overview.conversations}
          sub={`${overview.conversations_last_7d} in the last 7 days`}
        />
        <StatCard
          label="Recommendations"
          value={overview.recommendations}
          sub="rooms surfaced in chat"
        />
        <StatCard
          label="Viewings pending"
          value={overview.viewings_pending}
          sub="needs a decision"
        />
        <StatCard
          label="Avg match score"
          value={
            overview.avg_recommendation_score != null
              ? `${overview.avg_recommendation_score.toFixed(1)}%`
              : "—"
          }
          sub="across all recommendations"
        />
      </section>

      <section className="rounded-lg border border-border bg-background p-6">
        <div className="mb-4">
          <h2 className="font-semibold">Pilot scorecard</h2>
          <p className="mt-1 max-w-3xl text-sm text-muted-foreground">
            Factual workspace results you can use in a pilot review. Rates are calculated from
            recorded conversations and viewing outcomes—no estimated savings or marketing claims.
          </p>
        </div>
        <div className="grid gap-3 md:grid-cols-4">
          <StatCard
            label="Viewing request rate"
            value={`${overview.viewing_request_rate.toFixed(1)}%`}
            sub={`${overview.viewings_total} requests from ${overview.conversations} chats`}
          />
          <StatCard
            label="Viewing confirmation rate"
            value={`${overview.viewing_confirmation_rate.toFixed(1)}%`}
            sub="confirmed requests, including completed and no-shows"
          />
          <StatCard
            label="First AI response"
            value={formatDuration(overview.avg_first_response_seconds)}
            sub="average recorded response time"
          />
          <StatCard
            label="Human replies waiting"
            value={overview.human_handoffs_pending}
            sub={`${overview.human_handoffs_total} requested in total`}
          />
        </div>
      </section>

      {usage ? (
        <section className="rounded-lg border border-border bg-background p-6">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="font-semibold">AI usage this month</h2>
              <p className="mt-1 text-sm text-muted-foreground">
                Input and output tokens used by guest conversations in the current calendar month.
              </p>
            </div>
            <div className="text-right">
              <div className="text-lg font-semibold">{usage.tokens_used.toLocaleString()}</div>
              <div className="text-xs text-muted-foreground">
                {usage.token_cap > 0
                  ? `of ${usage.token_cap.toLocaleString()} tokens`
                  : "No monthly cap configured"}
              </div>
            </div>
          </div>
          {usage.token_cap > 0 ? (
            <div
              className="mt-4 h-2 overflow-hidden rounded-full bg-secondary"
              role="progressbar"
              aria-label="Monthly AI allowance used"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(usagePercent)}
            >
              <div
                className="h-full rounded-full bg-primary"
                style={{ width: `${usagePercent}%` }}
              />
            </div>
          ) : null}
          {!usage.enabled ? (
            <p className="mt-3 text-sm font-medium text-destructive">
              AI replies are currently paused.
            </p>
          ) : null}
        </section>
      ) : null}

      <section className="rounded-lg border border-border bg-background p-6">
        <h2 className="mb-4 font-semibold">Conversion funnel</h2>
        <div className="space-y-3">
          {overview.funnel.map((stage) => (
            <div key={stage.label} className="flex items-center gap-3 text-sm">
              <div className="w-48 text-muted-foreground">{stage.label}</div>
              <div className="relative h-8 flex-1 rounded-md bg-secondary/40">
                <div
                  className="absolute inset-y-0 left-0 rounded-md bg-primary/70"
                  style={{ width: `${(stage.count / maxFunnel) * 100}%` }}
                />
                <div className="absolute inset-0 flex items-center px-3 text-xs font-medium">
                  {stage.count}
                </div>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-lg border border-border bg-background p-6">
        <h2 className="mb-4 font-semibold">Chats per day (last 14 days)</h2>
        <div className="flex items-end gap-1">
          {overview.daily.map((d) => (
            <div key={d.date} className="flex flex-1 flex-col items-center gap-1">
              <div className="w-full">
                <div
                  className="mx-auto w-full rounded-t bg-primary/60"
                  style={{
                    height: `${(d.count / maxDaily) * 120 + 4}px`,
                    minHeight: "4px",
                  }}
                  title={`${d.date}: ${d.count}`}
                />
              </div>
              <div className="text-[9px] text-muted-foreground">{d.date.slice(5)}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="grid gap-3 md:grid-cols-2">
        <ListCard title="Top requested facilities" entries={overview.top_facilities} />
        <ListCard title="Top recommended rooms" entries={overview.top_rooms} />
      </section>
    </div>
  );
}

function StatCard({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="rounded-lg border border-border bg-background p-4">
      <div className="text-sm text-muted-foreground">{label}</div>
      <div className="mt-2 text-3xl font-semibold">{value}</div>
      {sub && <div className="mt-1 text-xs text-muted-foreground">{sub}</div>}
    </div>
  );
}

function formatDuration(seconds: number | null): string {
  if (seconds == null) return "—";
  if (seconds < 1) return "<1 sec";
  if (seconds < 60) return `${seconds.toFixed(1)} sec`;
  return `${(seconds / 60).toFixed(1)} min`;
}

function ListCard({
  title,
  entries,
}: {
  title: string;
  entries: { key: string; label: string; count: number }[];
}) {
  return (
    <div className="rounded-lg border border-border bg-background p-4">
      <h3 className="mb-3 font-semibold">{title}</h3>
      {entries.length === 0 ? (
        <p className="text-sm text-muted-foreground">No data yet.</p>
      ) : (
        <ul className="space-y-2 text-sm">
          {entries.map((e) => (
            <li key={e.key} className="flex items-center justify-between">
              <span>{e.label}</span>
              <span className="rounded-full bg-secondary px-2 py-0.5 text-xs">{e.count}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
