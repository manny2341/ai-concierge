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

  return (
    <div className="mx-auto max-w-6xl space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Analytics</h1>
        <p className="text-sm text-muted-foreground">
          Live counters across chats, recommendations, and viewings for this workspace.
        </p>
      </div>

      <section className="grid gap-3 md:grid-cols-4">
        <StatCard label="Conversations" value={overview.conversations} sub={`${overview.conversations_last_7d} in the last 7 days`} />
        <StatCard label="Recommendations" value={overview.recommendations} sub="rooms surfaced in chat" />
        <StatCard label="Viewings pending" value={overview.viewings_pending} sub="needs a decision" />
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
              <div className="text-[9px] text-muted-foreground">
                {d.date.slice(5)}
              </div>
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
