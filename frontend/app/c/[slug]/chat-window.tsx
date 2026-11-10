"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, ChevronDown, FileText, SendHorizontal, Sparkles } from "lucide-react";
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

const STARTER_PROMPTS = [
  "Find a quiet studio",
  "Show rooms under £1,100",
  "I need an accessible room",
  "Compare the best options",
] as const;

export function ChatWindow({
  sessionId,
  sessionToken,
  tenantName,
  tenantSlug,
  initialRoomName,
  initialPrompt,
}: {
  sessionId: string;
  sessionToken: string;
  tenantName: string;
  tenantSlug: string;
  initialRoomName?: string;
  initialPrompt?: string;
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
    initialPrompt ?? (initialRoomName ? `Tell me more about ${initialRoomName}` : ""),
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
            ? {
                ...m,
                content:
                  "I couldn't reach the property service just now. Please try again, or ask the property team for help.",
                streaming: false,
              }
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
      <div className="flex-1 space-y-3 rounded-[1.75rem] border border-black/10 bg-[#fffdf8] p-3 shadow-[0_24px_70px_rgba(43,36,31,0.08)] sm:p-5">
        <div ref={scrollRef} className="h-[420px] overflow-y-auto pr-2 md:h-[500px]">
          {messages.map((m) => {
            if (m.role === "recommendations") {
              return (
                <div key={m.id} className="motion-enter mb-4">
                  <div className="mb-3 flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.15em] text-black/45">
                    <Sparkles className="h-3.5 w-3.5 text-[#b77732]" aria-hidden="true" />
                    Suggested rooms, ranked for you
                  </div>
                  <div className="grid gap-4 md:grid-cols-2">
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
                      ? "max-w-[88%] rounded-2xl rounded-tr-sm bg-[#2b241f] px-4 py-3 text-sm leading-6 text-white"
                      : "max-w-[92%] rounded-2xl rounded-tl-sm border border-black/5 bg-[#f3eedf] px-4 py-3 text-sm leading-6 text-[#2b241f]"
                  }
                >
                  {m.content}
                  {m.role === "assistant" && "streaming" in m && m.streaming && (
                    <span className="ml-1 inline-block h-3 w-1 animate-pulse bg-current align-middle" />
                  )}
                  {m.role === "assistant" && m.sources && m.sources.length > 0 ? (
                    <details
                      className="group mt-3 border-t border-black/10 pt-2"
                      aria-label="Property sources used for this answer"
                    >
                      <summary className="flex cursor-pointer list-none items-center justify-between gap-4 text-[10px] font-semibold uppercase tracking-[0.12em] text-black/50 [&::-webkit-details-marker]:hidden">
                        <span className="inline-flex items-center gap-1.5">
                          <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                          {m.sources.length} property{" "}
                          {m.sources.length === 1 ? "source" : "sources"}
                        </span>
                        <ChevronDown
                          className="h-3.5 w-3.5 transition-transform group-open:rotate-180"
                          aria-hidden="true"
                        />
                      </summary>
                      <div className="mt-2 space-y-1.5">
                        {m.sources.map((source) => (
                          <div
                            key={source.document_id}
                            className="flex items-start justify-between gap-3 rounded-lg border border-black/10 bg-white/60 px-3 py-2 text-[11px] normal-case tracking-normal"
                          >
                            <span className="font-medium text-[#2b241f]">{source.title}</span>
                            <span className="shrink-0 text-black/45">
                              {source.sections.length > 0
                                ? `Sections ${source.sections.join(", ")}`
                                : "Property file"}
                            </span>
                          </div>
                        ))}
                      </div>
                    </details>
                  ) : null}
                </div>
              </div>
            );
          })}
        </div>

        {messages.length === 1 ? (
          <div className="rounded-2xl border border-black/10 bg-[#f8f4ea] p-3 sm:p-4">
            <p className="mb-2 flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-black/45">
              <Sparkles className="h-3.5 w-3.5 text-[#b77732]" aria-hidden="true" />
              Try a guest request
            </p>
            <div className="grid gap-2 sm:grid-cols-2">
              {(initialRoomName
                ? [
                    `What facilities does ${initialRoomName} have?`,
                    `Why might ${initialRoomName} suit me?`,
                    `How much is ${initialRoomName}?`,
                    `Can I request a viewing?`,
                  ]
                : STARTER_PROMPTS
              ).map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => send(prompt)}
                  disabled={busy}
                  className="group flex min-h-11 items-center justify-between gap-3 rounded-xl border border-black/10 bg-[#fffdf8] px-3 py-2 text-left text-xs font-medium text-[#2b241f] transition-colors hover:border-[#74806d] hover:bg-white disabled:opacity-50"
                >
                  <span>{prompt}</span>
                  <ArrowUpRight
                    className="h-3.5 w-3.5 shrink-0 text-black/35 transition-colors group-hover:text-[#74806d]"
                    aria-hidden="true"
                  />
                </button>
              ))}
            </div>
          </div>
        ) : null}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            send(input);
          }}
          className="flex gap-2 border-t border-black/10 pt-3"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={busy ? "Waiting…" : `Ask ${tenantName} anything`}
            disabled={busy}
            className="min-h-11 flex-1 rounded-xl border border-black/15 bg-white px-3 py-2 text-sm outline-none focus:border-[#74806d] focus:ring-2 focus:ring-[#74806d]/20 disabled:opacity-50"
          />
          <button
            type="submit"
            disabled={busy || !input.trim()}
            className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-[#2b241f] px-4 text-sm font-medium text-white transition-colors hover:bg-[#4a3d35] disabled:opacity-50"
          >
            <span className="hidden sm:inline">Send</span>
            <SendHorizontal className="h-4 w-4" aria-hidden="true" />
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
