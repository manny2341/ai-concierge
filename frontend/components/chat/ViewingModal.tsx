"use client";

import { useState } from "react";
type Status = "idle" | "submitting" | "success" | "error";

type ViewingRoom = {
  room_id: string;
  room_name: string;
  property_name: string;
};

export function ViewingModal({
  sessionId,
  sessionToken,
  room,
  onClose,
}: {
  sessionId: string;
  sessionToken: string;
  room: ViewingRoom;
  onClose: () => void;
}) {
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setStatus("submitting");
    setError(null);

    const form = new FormData(e.currentTarget);
    const dateStr = String(form.get("date") ?? "");
    const timeStr = String(form.get("time") ?? "");
    const preferred = new Date(`${dateStr}T${timeStr}:00`);
    if (Number.isNaN(preferred.getTime())) {
      setStatus("error");
      setError("Pick a valid date and time.");
      return;
    }

    const payload = {
      room_id: room.room_id,
      preferred_datetime: preferred.toISOString(),
      guest_email: String(form.get("email") ?? "").trim(),
      guest_name: String(form.get("name") ?? "").trim() || null,
      guest_phone: String(form.get("phone") ?? "").trim() || null,
      notes: String(form.get("notes") ?? "").trim() || null,
    };

    const res = await fetch(`/api/v1/chat/${sessionId}/viewings`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Chat-Session-Token": sessionToken,
      },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      setStatus("error");
      setError((body?.detail as string) ?? `Something went wrong (${res.status}).`);
      return;
    }
    setStatus("success");
  }

  // Suggested date: next weekday, 15:00 local.
  const now = new Date();
  const suggested = new Date(now);
  const daysToAdd = now.getDay() === 5 ? 3 : now.getDay() === 6 ? 2 : 1;
  suggested.setDate(now.getDate() + daysToAdd);
  const defaultDate = suggested.toISOString().slice(0, 10);
  const defaultTime = "15:00";

  return (
    <div className="motion-backdrop fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="motion-modal w-full max-w-md rounded-lg border border-border bg-background p-6 shadow-lg">
        <div className="mb-4 flex items-start justify-between">
          <div>
            <h2 className="text-lg font-semibold">Request a viewing</h2>
            <p className="text-sm text-muted-foreground">
              {room.room_name} · {room.property_name}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-muted-foreground hover:text-foreground"
            aria-label="Close"
          >
            ✕
          </button>
        </div>

        {status === "success" ? (
          <div className="rounded-md border border-primary/30 bg-primary/5 p-4 text-sm">
            <div className="font-medium">Request sent!</div>
            <p className="mt-1 text-muted-foreground">
              The team will confirm shortly. You&apos;ll receive a calendar invite by email once
              they do.
            </p>
            <button
              type="button"
              onClick={onClose}
              className="mt-3 rounded-md bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground hover:opacity-90"
            >
              Done
            </button>
          </div>
        ) : (
          <form onSubmit={onSubmit} className="space-y-3">
            {error && (
              <div className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {error}
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">
              <label className="block">
                <span className="mb-1 block text-xs font-medium">Date</span>
                <input
                  name="date"
                  type="date"
                  required
                  defaultValue={defaultDate}
                  min={new Date().toISOString().slice(0, 10)}
                  className="block h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-xs font-medium">Time</span>
                <input
                  name="time"
                  type="time"
                  required
                  defaultValue={defaultTime}
                  className="block h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                />
              </label>
            </div>

            <label className="block">
              <span className="mb-1 block text-xs font-medium">Your name</span>
              <input
                name="name"
                type="text"
                autoComplete="name"
                required
                placeholder="Steady Manny"
                className="block h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              />
            </label>

            <label className="block">
              <span className="mb-1 block text-xs font-medium">Email</span>
              <input
                name="email"
                type="email"
                required
                autoComplete="email"
                placeholder="you@example.com"
                className="block h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              />
            </label>

            <label className="block">
              <span className="mb-1 block text-xs font-medium">Phone (optional)</span>
              <input
                name="phone"
                type="tel"
                autoComplete="tel"
                placeholder="+44 …"
                className="block h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              />
            </label>

            <label className="block">
              <span className="mb-1 block text-xs font-medium">Notes (optional)</span>
              <textarea
                name="notes"
                rows={2}
                placeholder="Anything you'd like the team to know."
                className="block w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              />
            </label>

            <button
              type="submit"
              disabled={status === "submitting"}
              className="inline-flex h-10 w-full items-center justify-center rounded-md bg-primary text-sm font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50"
            >
              {status === "submitting" ? "Sending…" : "Send request"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
