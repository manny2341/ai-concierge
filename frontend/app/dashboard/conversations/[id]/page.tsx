import Link from "next/link";
import { apiFetch, type ConversationDetailJson } from "@/lib/api";
import { requireSession } from "@/lib/session";
import { HandoffActions } from "./handoff-actions";

export const dynamic = "force-dynamic";

export default async function ConversationDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const session = await requireSession();
  const conv = await apiFetch<ConversationDetailJson>(`/conversations/${id}`, {
    token: session.token,
  });

  const started = new Date(conv.started_at);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <Link
          href="/dashboard/conversations"
          className="text-sm text-muted-foreground hover:underline"
        >
          ← All conversations
        </Link>
      </div>

      <header className="rounded-lg border border-border bg-background p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-semibold">Conversation</h1>
            <p className="text-xs text-muted-foreground">
              Started {started.toLocaleString()} · {conv.message_count} messages · status{" "}
              <span className="uppercase">{conv.status}</span>
            </p>
          </div>
          {conv.status === "needs_attention" || conv.status === "resolved" ? (
            <HandoffActions conversationId={conv.id} status={conv.status} />
          ) : null}
        </div>
        {conv.guest_email ? (
          <div className="mt-4 rounded-md border border-amber-300/60 bg-amber-50 p-3 text-sm text-amber-950">
            <div className="font-medium">
              {conv.status === "needs_attention" ? "Human reply requested" : "Guest contact"}
            </div>
            <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs">
              {conv.guest_name ? <span>{conv.guest_name}</span> : null}
              <a href={`mailto:${conv.guest_email}`} className="underline underline-offset-2">
                {conv.guest_email}
              </a>
              {conv.guest_phone ? (
                <a href={`tel:${conv.guest_phone}`} className="underline underline-offset-2">
                  {conv.guest_phone}
                </a>
              ) : null}
            </div>
          </div>
        ) : null}
        {Object.keys(conv.preferences).length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {Object.entries(conv.preferences)
              .filter(([, v]) => v != null && !(Array.isArray(v) && v.length === 0))
              .map(([k, v]) => (
                <span
                  key={k}
                  className="rounded-full border border-border bg-secondary px-2 py-0.5 text-xs"
                >
                  {k.replace(/_/g, " ")}: {Array.isArray(v) ? v.join(", ") : String(v)}
                </span>
              ))}
          </div>
        )}
      </header>

      <div className="space-y-3">
        {conv.messages.map((m) => (
          <div
            key={m.id}
            className={
              m.role === "user"
                ? "flex justify-end"
                : m.role === "assistant"
                  ? "flex justify-start"
                  : "flex justify-center"
            }
          >
            <div
              className={
                m.role === "user"
                  ? "max-w-[80%] rounded-2xl rounded-tr-sm bg-primary px-4 py-2 text-sm text-primary-foreground"
                  : m.role === "assistant"
                    ? "max-w-[80%] rounded-2xl rounded-tl-sm bg-secondary px-4 py-2 text-sm text-foreground"
                    : "max-w-[80%] rounded-md border border-dashed border-border bg-background px-4 py-2 text-xs text-muted-foreground"
              }
            >
              <div className="whitespace-pre-wrap">{m.content}</div>
              <div
                className={
                  m.role === "user"
                    ? "mt-1 text-right text-[10px] opacity-70"
                    : "mt-1 text-[10px] text-muted-foreground"
                }
              >
                {new Date(m.created_at).toLocaleTimeString()}
                {m.model ? ` · ${m.model}` : ""}
                {m.retrieved_chunks.length > 0
                  ? ` · ${m.retrieved_chunks.length} context chunk(s)`
                  : ""}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
