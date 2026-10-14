"use client";

import { useTransition } from "react";
import { updateViewingStatusAction } from "@/lib/actions";
import type { ViewingJson } from "@/lib/api";

const STATUS_STYLE: Record<ViewingJson["status"], string> = {
  pending: "bg-yellow-100 text-yellow-800",
  confirmed: "bg-green-100 text-green-800",
  declined: "bg-red-100 text-red-800",
  cancelled: "bg-gray-100 text-gray-700",
  completed: "bg-blue-100 text-blue-800",
  no_show: "bg-orange-100 text-orange-800",
};

export function ViewingRow({ viewing }: { viewing: ViewingJson }) {
  const [pending, start] = useTransition();
  const when = new Date(viewing.preferred_datetime);

  return (
    <div className="rounded-lg border border-border bg-background p-4">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="font-semibold">{viewing.room_name}</span>
            <span className="text-sm text-muted-foreground">at {viewing.property_name}</span>
            <span className={`rounded-full px-2 py-0.5 text-xs ${STATUS_STYLE[viewing.status]}`}>
              {viewing.status.replace("_", " ")}
            </span>
          </div>
          <div className="mt-2 text-sm">
            <span className="font-medium">
              {when.toLocaleDateString(undefined, {
                weekday: "long",
                day: "numeric",
                month: "long",
                year: "numeric",
              })}
            </span>{" "}
            at{" "}
            <span className="font-medium">
              {when.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })}
            </span>
          </div>
          <div className="mt-1 text-xs text-muted-foreground">
            {viewing.guest_name ?? "(no name)"} · {viewing.guest_email}
            {viewing.guest_phone ? ` · ${viewing.guest_phone}` : ""}
          </div>
          {viewing.notes && (
            <p className="mt-2 rounded-md border border-dashed border-border bg-secondary/40 px-3 py-2 text-xs">
              {viewing.notes}
            </p>
          )}
          {viewing.confirmed_at && (
            <div className="mt-1 text-[11px] text-muted-foreground">
              Confirmed {new Date(viewing.confirmed_at).toLocaleString()}
            </div>
          )}
        </div>

        {viewing.status === "pending" ? (
          <div className="flex flex-col gap-2">
            <button
              type="button"
              disabled={pending}
              onClick={() =>
                start(() => {
                  void updateViewingStatusAction(viewing.id, "confirmed");
                })
              }
              className="rounded-md bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50"
            >
              Confirm
            </button>
            <button
              type="button"
              disabled={pending}
              onClick={() => {
                if (!confirm("Decline this viewing? The guest will be notified.")) return;
                start(() => {
                  void updateViewingStatusAction(viewing.id, "declined");
                });
              }}
              className="rounded-md border border-border px-3 py-1.5 text-xs font-medium hover:bg-secondary disabled:opacity-50"
            >
              Decline
            </button>
          </div>
        ) : viewing.status === "confirmed" ? (
          <div className="flex min-w-32 flex-col gap-2">
            <a
              href={`/dashboard/viewings/${viewing.id}/calendar`}
              className="rounded-md border border-border px-3 py-1.5 text-center text-xs font-medium hover:bg-secondary"
            >
              Add to calendar
            </a>
            <button
              type="button"
              disabled={pending}
              onClick={() =>
                start(() => {
                  void updateViewingStatusAction(viewing.id, "completed");
                })
              }
              className="rounded-md bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50"
            >
              Mark completed
            </button>
            <button
              type="button"
              disabled={pending}
              onClick={() => {
                if (!confirm("Mark this viewing as a no-show?")) return;
                start(() => {
                  void updateViewingStatusAction(viewing.id, "no_show");
                });
              }}
              className="rounded-md border border-border px-3 py-1.5 text-xs font-medium hover:bg-secondary disabled:opacity-50"
            >
              Mark no-show
            </button>
          </div>
        ) : null}
      </div>
    </div>
  );
}
