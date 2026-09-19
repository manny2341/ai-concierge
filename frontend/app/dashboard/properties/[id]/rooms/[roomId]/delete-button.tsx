"use client";

import { useTransition } from "react";
import { deleteRoomAction } from "@/lib/actions";

export function DeleteRoomButton({
  propertyId,
  roomId,
}: {
  propertyId: string;
  roomId: string;
}) {
  const [pending, start] = useTransition();

  return (
    <button
      type="button"
      disabled={pending}
      onClick={() => {
        if (!confirm("Delete this room?")) return;
        start(() => {
          void deleteRoomAction(propertyId, roomId);
        });
      }}
      className="rounded-md border border-destructive/40 px-3 py-2 text-sm text-destructive hover:bg-destructive/10 disabled:opacity-50"
    >
      {pending ? "Deleting…" : "Delete room"}
    </button>
  );
}
