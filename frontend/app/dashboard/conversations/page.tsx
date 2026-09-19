import Link from "next/link";
import { apiFetch, type ConversationJson, type TenantJson } from "@/lib/api";
import { requireSession } from "@/lib/session";

export const dynamic = "force-dynamic";

export default async function ConversationsPage() {
  const session = await requireSession();
  const [tenant, convs] = await Promise.all([
    apiFetch<TenantJson>("/tenants/current", { token: session.token }),
    apiFetch<ConversationJson[]>("/conversations", { token: session.token }),
  ]);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Conversations</h1>
        <p className="text-sm text-muted-foreground">
          Chats with prospects on <code className="rounded bg-muted px-1 py-0.5 text-xs">/c/{tenant.slug}</code>{" "}
          — <a
            href={`/c/${tenant.slug}`}
            target="_blank"
            rel="noreferrer"
            className="underline"
          >
            open the guest chat
          </a>{" "}
          in another tab to start one.
        </p>
      </div>

      {convs.length === 0 ? (
        <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
          No conversations yet. Once a prospect messages the concierge, transcripts will show up here.
        </div>
      ) : (
        <div className="overflow-hidden rounded-lg border border-border bg-background">
          <table className="w-full text-sm">
            <thead className="bg-secondary/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
              <tr>
                <th className="px-4 py-2">Started</th>
                <th className="px-4 py-2">Status</th>
                <th className="px-4 py-2">Messages</th>
                <th className="px-4 py-2">Captured preferences</th>
              </tr>
            </thead>
            <tbody>
              {convs.map((c) => (
                <tr key={c.id} className="border-t border-border">
                  <td className="px-4 py-3">
                    <Link
                      href={`/dashboard/conversations/${c.id}`}
                      className="font-medium hover:underline"
                    >
                      {new Date(c.started_at).toLocaleString()}
                    </Link>
                  </td>
                  <td className="px-4 py-3">
                    <span className="rounded-full border border-border px-2 py-0.5 text-xs uppercase tracking-wide">
                      {c.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-muted-foreground">{c.message_count}</td>
                  <td className="px-4 py-3 text-muted-foreground">
                    <PrefsSummary prefs={c.preferences} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function PrefsSummary({ prefs }: { prefs: Record<string, unknown> }) {
  const entries = Object.entries(prefs).filter(([, v]) => {
    if (v == null) return false;
    if (Array.isArray(v) && v.length === 0) return false;
    return true;
  });
  if (entries.length === 0) return <span className="italic">none yet</span>;
  return (
    <span className="line-clamp-1">
      {entries.slice(0, 3).map(([k, v]) => `${k.replace(/_/g, " ")}: ${Array.isArray(v) ? v.join(", ") : v}`).join(" · ")}
    </span>
  );
}
