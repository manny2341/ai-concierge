"use client";

import { useState } from "react";

type Status = "idle" | "submitting" | "success" | "error";

export function HumanHandoffModal({
  sessionId,
  sessionToken,
  tenantName,
  onClose,
}: {
  sessionId: string;
  sessionToken: string;
  tenantName: string;
  onClose: () => void;
}) {
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);
  const [confirmation, setConfirmation] = useState("");

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setStatus("submitting");
    setError(null);

    const form = new FormData(event.currentTarget);
    try {
      const response = await fetch(`/api/v1/chat/${sessionId}/handoff`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Chat-Session-Token": sessionToken,
        },
        body: JSON.stringify({
          guest_email: String(form.get("email") ?? "").trim(),
          guest_name: String(form.get("name") ?? "").trim() || null,
          guest_phone: String(form.get("phone") ?? "").trim() || null,
          message: String(form.get("message") ?? "").trim() || null,
        }),
      });
      const body = (await response.json().catch(() => ({}))) as {
        detail?: string;
        message?: string;
      };
      if (!response.ok) {
        setStatus("error");
        setError(body.detail ?? `Something went wrong (${response.status}).`);
        return;
      }

      setConfirmation(body.message ?? "Your request is in the team's inbox.");
      setStatus("success");
    } catch {
      setStatus("error");
      setError("We could not reach the property team. Check your connection and try again.");
    }
  }

  return (
    <div className="motion-backdrop fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="handoff-title"
        onKeyDown={(event) => {
          if (event.key === "Escape" && status !== "submitting") onClose();
        }}
        className="motion-modal w-full max-w-md rounded-lg border border-border bg-background p-6 shadow-lg"
      >
        <div className="mb-4 flex items-start justify-between gap-4">
          <div>
            <h2 id="handoff-title" className="text-lg font-semibold">
              Talk to a person
            </h2>
            <p className="text-sm text-muted-foreground">
              Send your request to the {tenantName} team.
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
            <div className="font-medium">A person will follow up</div>
            <p className="mt-1 text-muted-foreground">{confirmation}</p>
            <button
              type="button"
              onClick={onClose}
              className="mt-3 rounded-md bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground hover:opacity-90"
            >
              Return to chat
            </button>
          </div>
        ) : (
          <form onSubmit={onSubmit} className="space-y-3">
            {error ? (
              <div
                role="alert"
                className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
              >
                {error}
              </div>
            ) : null}

            <label className="block">
              <span className="mb-1 block text-xs font-medium">Your name</span>
              <input
                name="name"
                type="text"
                autoFocus
                autoComplete="name"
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
                className="block h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              />
            </label>

            <label className="block">
              <span className="mb-1 block text-xs font-medium">Phone (optional)</span>
              <input
                name="phone"
                type="tel"
                autoComplete="tel"
                className="block h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              />
            </label>

            <label className="block">
              <span className="mb-1 block text-xs font-medium">How can the team help?</span>
              <textarea
                name="message"
                rows={3}
                maxLength={1000}
                placeholder="For example: I need help choosing between two rooms."
                className="block w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              />
            </label>

            <p className="text-xs leading-5 text-muted-foreground">
              Your contact details and message will be shared with this property&apos;s staff so
              they can reply.
            </p>

            <button
              type="submit"
              disabled={status === "submitting"}
              className="inline-flex h-10 w-full items-center justify-center rounded-md bg-primary text-sm font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50"
            >
              {status === "submitting" ? "Sending…" : "Ask the team to contact me"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
