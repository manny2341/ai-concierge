"use client";

import { useEffect, useRef, useState } from "react";
import { HumanHandoffModal } from "@/components/chat/HumanHandoffModal";
import type { AnswerSourceJson, RecommendationJson } from "@/lib/api";
import { RoomCard } from "@/components/chat/RoomCard";

type Preferences = Record<string, unknown>;

type Message =
  | { id: string; role: "user"; content: string }
  | {
      id: string;
      role: "assistant";
      content: string;
      streaming?: boolean;
      sources?: AnswerSourceJson[];
    }
  | { id: string; role: "recommendations"; rooms: RecommendationJson[] };

const OPENERS = ["Hi there — I can help you find a room. What are you looking for?"];

export function ChatWindow({
  sessionId,
  sessionToken,
  tenantName,
  tenantSlug,
  initialRoomName,
}: {
  sessionId: string;
  sessionToken: string;
  tenantName: string;
  tenantSlug: string;
  initialRoomName?: string;
}) {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "opener",
      role: "assistant",
      content: initialRoomName
        ? `You're asking about ${initialRoomName}. What would you like to know?`
        : OPENERS[0],
    },
  ]);
  const [prefs, setPrefs] = useState<Preferences>({});
  const [input, setInput] = useState(
    initialRoomName ? `Tell me more about ${initialRoomName}` : "",
  );
  const [busy, setBusy] = useState(false);
  const [handoffOpen, setHandoffOpen] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  async function send(content: string) {
    if (!content.trim() || busy) return;
    setBusy(true);
    setInput("");

    const userId = `u-${Date.now()}`;
    const assistantId = `a-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      { id: userId, role: "user", content },
      { id: assistantId, role: "assistant", content: "", streaming: true },
    ]);

    const res = await fetch(`/api/v1/chat/${sessionId}/message`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Chat-Session-Token": sessionToken,
      },
      body: JSON.stringify({ content }),
    });

    if (!res.ok || !res.body) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? { ...m, content: "Sorry — something went wrong.", streaming: false }
            : m,
        ),
      );
      setBusy(false);
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let assistantText = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      let blockEnd;
      while ((blockEnd = buffer.indexOf("\n\n")) !== -1) {
        const block = buffer.slice(0, blockEnd);
        buffer = buffer.slice(blockEnd + 2);
        for (const line of block.split("\n")) {
          if (!line.startsWith("data: ")) continue;
          const payload = JSON.parse(line.slice(6));
          if (payload.type === "delta") {
            assistantText += payload.text as string;
            const snap = assistantText;
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, content: snap } : m)),
            );
          } else if (payload.type === "preferences") {
            setPrefs(payload.preferences as Preferences);
          } else if (payload.type === "recommendations") {
            const rooms = payload.rooms as RecommendationJson[];
            setMessages((prev) => [
              ...prev.filter((m) => m.id !== assistantId),
              {
                id: `r-${Date.now()}`,
                role: "recommendations",
                rooms,
              },
              // Re-append the (streaming) assistant message so it lands *after* the cards.
              ...prev.filter((m) => m.id === assistantId),
            ]);
          } else if (payload.type === "assistant_message") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, content: payload.content, streaming: false } : m,
              ),
            );
          } else if (payload.type === "sources") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, sources: payload.sources as AnswerSourceJson[] } : m,
              ),
            );
          }
        }
      }
    }
    setBusy(false);
  }

  return (
    <div className="motion-enter motion-enter-delay-1 flex flex-1 flex-col gap-3">
      <div className="flex-1 space-y-3 rounded-lg border border-border bg-background p-4 shadow-sm">
        <div ref={scrollRef} className="h-[420px] overflow-y-auto pr-2 md:h-[500px]">
          {messages.map((m) => {
            if (m.role === "recommendations") {
              return (
                <div key={m.id} className="motion-enter mb-4">
                  <div className="mb-2 text-xs uppercase tracking-wide text-muted-foreground">
                    Suggested rooms
                  </div>
                  <div className="grid gap-3 md:grid-cols-3">
                    {m.rooms.map((rec) => (
                      <RoomCard
                        key={rec.room_id}
                        rec={rec}
                        sessionId={sessionId}
                        sessionToken={sessionToken}
                        tenantSlug={tenantSlug}
                      />
                    ))}
                  </div>
                </div>
              );
            }
            return (
              <div
                key={m.id}
                className={
                  m.role === "user"
                    ? "motion-enter mb-3 flex justify-end"
                    : "motion-enter mb-3 flex justify-start"
                }
              >
                <div
                  className={
                    m.role === "user"
                      ? "max-w-[85%] rounded-2xl rounded-tr-sm bg-primary px-4 py-2 text-sm text-primary-foreground"
                      : "max-w-[85%] rounded-2xl rounded-tl-sm bg-secondary px-4 py-2 text-sm text-foreground"
                  }
                >
                  {m.content}
                  {m.role === "assistant" && "streaming" in m && m.streaming && (
                    <span className="ml-1 inline-block h-3 w-1 animate-pulse bg-current align-middle" />
                  )}
                  {m.role === "assistant" && m.sources && m.sources.length > 0 ? (
                    <div
                      className="mt-3 border-t border-black/10 pt-2"
                      aria-label="Property sources used for this answer"
                    >
                      <p className="text-[10px] font-medium uppercase tracking-[0.12em] text-muted-foreground">
                        Property sources used
                      </p>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {m.sources.map((source) => (
                          <span
                            key={source.document_id}
                            className="rounded-full border border-black/15 bg-background/60 px-2 py-1 text-[10px] leading-none text-muted-foreground"
                            title={`Sections ${source.sections.join(", ")}`}
                          >
                            {source.title}
                          </span>
                        ))}
                      </div>
                    </div>
                  ) : null}
                </div>
              </div>
            );
          })}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            send(input);
          }}
          className="flex gap-2 border-t border-border pt-3"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={busy ? "Waiting…" : `Ask ${tenantName} anything`}
            disabled={busy}
            className="flex-1 rounded-md border border-input bg-background px-3 py-2 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/40 disabled:opacity-50"
          />
          <button
            type="submit"
            disabled={busy || !input.trim()}
            className="inline-flex h-10 items-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50"
          >
            Send
          </button>
        </form>

        <div className="flex items-center justify-between gap-3 pt-1 text-xs text-muted-foreground">
          <span>Need help from the property team?</span>
          <button
            type="button"
            onClick={() => setHandoffOpen(true)}
            className="font-medium text-foreground underline underline-offset-4"
          >
            Talk to a person
          </button>
        </div>

        <AiDisclosure />
      </div>

      {Object.keys(prefs).length > 0 && <PreferencesCard prefs={prefs} />}
      {handoffOpen ? (
        <HumanHandoffModal
          sessionId={sessionId}
          sessionToken={sessionToken}
          tenantName={tenantName}
          onClose={() => setHandoffOpen(false)}
        />
      ) : null}
    </div>
  );
}

/**
 * Required disclosure, not decoration.
 *
 * The EU AI Act's transparency obligation (Article 50) requires that a person
 * is told they are interacting with an AI system, and GDPR Article 13 requires
 * telling them what happens to the data they hand over. A guest types a phone
 * number and a budget into this box, and that is then processed by an LLM and
 * shown to staff. Saying so is cheap; not saying so is the kind of thing a
 * pilot tenant's legal review stops a rollout over.
 *
 * Kept adjacent to the input rather than buried in a footer, because it has to
 * be visible at the moment someone decides what to type.
 */
function AiDisclosure() {
  // Unset until the policy is published, in which case the sentence is still
  // shown — the disclosure is the obligation, the link is the courtesy. Better
  // a disclosure with no link than a link to a 404.
  const privacyUrl = process.env.NEXT_PUBLIC_PRIVACY_POLICY_URL;

  return (
    <p className="pt-2 text-center text-[11px] leading-relaxed text-muted-foreground">
      You&apos;re chatting with an AI assistant, not a person. It can make mistakes — please confirm
      anything important with the team. What you send is used to suggest rooms and is shared with
      this property&apos;s staff. Don&apos;t include payment details or ID numbers.
      {privacyUrl ? (
        <>
          {" "}
          <a
            href={privacyUrl}
            target="_blank"
            rel="noreferrer noopener"
            className="underline hover:text-foreground"
          >
            Privacy policy
          </a>
          .
        </>
      ) : null}
    </p>
  );
}

function PreferencesCard({ prefs }: { prefs: Preferences }) {
  const entries = Object.entries(prefs).filter(([, v]) => {
    if (v == null) return false;
    if (Array.isArray(v) && v.length === 0) return false;
    return true;
  });
  if (entries.length === 0) return null;
  return (
    <div className="rounded-lg border border-dashed border-border bg-background/70 p-3 text-xs text-muted-foreground">
      <div className="mb-1 font-medium text-foreground">What I&apos;ve heard so far</div>
      <div className="flex flex-wrap gap-2">
        {entries.map(([k, v]) => (
          <span key={k} className="rounded-full border border-border bg-secondary px-2 py-0.5">
            {formatKey(k)}: {formatValue(v)}
          </span>
        ))}
      </div>
    </div>
  );
}

function formatKey(k: string): string {
  return k.replace(/_/g, " ");
}

function formatValue(v: unknown): string {
  if (Array.isArray(v)) return v.join(", ");
  return String(v);
}
