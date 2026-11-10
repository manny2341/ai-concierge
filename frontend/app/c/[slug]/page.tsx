import { apiFetch, type ChatSessionJson } from "@/lib/api";
import { notFound } from "next/navigation";
import { GuestNav } from "@/components/chat/GuestNav";
import { ChatWindow } from "./chat-window";
import { EmbedCloseButton } from "./embed-close";

export const dynamic = "force-dynamic";

export default async function PublicChatPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ embed?: string; room?: string; prompt?: string }>;
}) {
  const { slug } = await params;
  // Inside the widget's iframe the panel already frames the conversation, so
  // the page drops its own header, gradient and footer and fills the frame.
  const query = await searchParams;
  const embedded = query.embed === "1";
  const initialRoomName = query.room?.trim().slice(0, 128) || undefined;
  const initialPrompt = query.prompt?.trim().slice(0, 240) || undefined;

  let session: ChatSessionJson;
  try {
    session = await apiFetch<ChatSessionJson>("/chat/session", {
      method: "POST",
      body: JSON.stringify({ tenant_slug: slug, channel: "web" }),
    });
  } catch {
    notFound();
  }

  if (embedded) {
    return (
      <main className="flex h-dvh flex-col bg-background">
        <header className="flex shrink-0 items-center justify-between border-b border-border px-4 py-3">
          <div className="min-w-0">
            <div className="text-[11px] uppercase tracking-wide text-muted-foreground">
              AI concierge
            </div>
            <h1 className="truncate text-sm font-semibold">{session.tenant_name}</h1>
          </div>
          <div className="flex items-center gap-3">
            <a
              href={`/c/${slug}/rooms`}
              target="_blank"
              rel="noreferrer"
              className="text-xs font-medium underline underline-offset-4"
            >
              Rooms
            </a>
            <EmbedCloseButton />
          </div>
        </header>

        <div className="flex min-h-0 flex-1 flex-col p-3">
          <ChatWindow
            sessionId={session.session_id}
            sessionToken={session.session_token}
            tenantName={session.tenant_name}
            tenantSlug={slug}
            initialRoomName={initialRoomName}
            initialPrompt={initialPrompt}
          />
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-gradient-to-b from-secondary/40 to-background">
      <div className="mx-auto flex min-h-screen max-w-3xl flex-col px-4 py-6 md:py-10">
        <GuestNav slug={slug} tenantName={session.tenant_name} active="chat" />

        <ChatWindow
          sessionId={session.session_id}
          sessionToken={session.session_token}
          tenantName={session.tenant_name}
          tenantSlug={slug}
          initialRoomName={initialRoomName}
          initialPrompt={initialPrompt}
        />

        <p className="mt-4 text-center text-xs text-muted-foreground">
          Powered by AI Concierge · <span className="font-mono">/c/{slug}</span>
        </p>
      </div>
    </main>
  );
}
