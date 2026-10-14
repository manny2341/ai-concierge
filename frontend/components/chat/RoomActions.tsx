"use client";

import Link from "next/link";
import { useState } from "react";
import type { ChatSessionJson } from "@/lib/api";
import { ViewingModal } from "./ViewingModal";

type RoomSummary = {
  room_id: string;
  room_name: string;
  property_name: string;
};

export function RoomActions({ slug, room }: { slug: string; room: RoomSummary }) {
  const [session, setSession] = useState<ChatSessionJson | null>(null);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function requestViewing() {
    if (session) {
      setOpen(true);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const response = await fetch("/api/v1/chat/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tenant_slug: slug, channel: "web" }),
      });
      if (!response.ok) throw new Error("Could not start a viewing request.");
      const nextSession = (await response.json()) as ChatSessionJson;
      setSession(nextSession);
      setOpen(true);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not start a viewing request.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2">
        <button
          type="button"
          onClick={requestViewing}
          disabled={loading}
          className="inline-flex min-h-12 items-center justify-center rounded-full bg-black px-5 text-sm font-medium text-white hover:bg-black/80 disabled:opacity-50"
        >
          {loading ? "Opening…" : "Request a viewing"}
        </button>
        <Link
          href={`/c/${slug}?room=${encodeURIComponent(room.room_name)}`}
          className="inline-flex min-h-12 items-center justify-center rounded-full border border-black/20 px-5 text-sm font-medium hover:bg-black/5"
        >
          Ask about this room
        </Link>
      </div>
      {error ? (
        <p role="alert" className="mt-3 text-sm text-destructive">
          {error}
        </p>
      ) : null}
      {open && session ? (
        <ViewingModal
          sessionId={session.session_id}
          sessionToken={session.session_token}
          room={room}
          onClose={() => setOpen(false)}
        />
      ) : null}
    </>
  );
}
