import { apiFetch, type ViewingJson } from "@/lib/api";
import { requireSession } from "@/lib/session";
import { ViewingRow } from "./viewing-row";

export const dynamic = "force-dynamic";

const STATUS_ORDER: Record<ViewingJson["status"], number> = {
  pending: 0,
  confirmed: 1,
  completed: 2,
  declined: 3,
  cancelled: 4,
  no_show: 5,
};

export default async function ViewingsPage() {
  const session = await requireSession();
  const viewings = await apiFetch<ViewingJson[]>("/viewings", { token: session.token });

  const sorted = [...viewings].sort((a, b) => {
    const s = STATUS_ORDER[a.status] - STATUS_ORDER[b.status];
    if (s !== 0) return s;
    return a.preferred_datetime.localeCompare(b.preferred_datetime);
  });
  const pending = sorted.filter((v) => v.status === "pending");
  const other = sorted.filter((v) => v.status !== "pending");

  return (
    <div className="mx-auto max-w-5xl space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Viewings</h1>
        <p className="text-sm text-muted-foreground">
          Confirm guest requests, add appointments to your calendar, and record the outcome.
        </p>
      </div>

      <section>
        <h2 className="mb-3 font-semibold">Needs a decision ({pending.length})</h2>
        {pending.length === 0 ? (
          <div className="rounded-lg border border-dashed border-border p-6 text-center text-sm text-muted-foreground">
            You&apos;re all caught up.
          </div>
        ) : (
          <div className="space-y-3">
            {pending.map((v) => (
              <ViewingRow key={v.id} viewing={v} />
            ))}
          </div>
        )}
      </section>

      {other.length > 0 && (
        <section>
          <h2 className="mb-3 font-semibold">History ({other.length})</h2>
          <div className="space-y-3">
            {other.map((v) => (
              <ViewingRow key={v.id} viewing={v} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
