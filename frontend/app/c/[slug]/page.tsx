import { apiFetch, type ChatSessionJson } from "@/lib/api";
import { notFound } from "next/navigation";
import { ChatWindow } from "./chat-window";

export const dynamic = "force-dynamic";

export default async function PublicChatPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;

  let session: ChatSessionJson;
  try {
    session = await apiFetch<ChatSessionJson>("/chat/session", {
      method: "POST",
      body: JSON.stringify({ tenant_slug: slug, channel: "web" }),
    });
  } catch {
    notFound();
  }

  return (
    <main className="min-h-screen bg-gradient-to-b from-secondary/40 to-background">
      <div className="mx-auto flex min-h-screen max-w-3xl flex-col px-4 py-6 md:py-10">
        <header className="mb-4">
          <div className="text-xs uppercase tracking-wide text-muted-foreground">
            AI concierge
          </div>
          <h1 className="text-xl font-semibold tracking-tight md:text-2xl">
            {session.tenant_name}
          </h1>
        </header>

        <ChatWindow
          sessionId={session.session_id}
          sessionToken={session.session_token}
          tenantName={session.tenant_name}
        />

        <p className="mt-4 text-center text-xs text-muted-foreground">
          Powered by AI Concierge · <span className="font-mono">/c/{slug}</span>
        </p>
      </div>
    </main>
  );
}
