"use client";

import { useTransition } from "react";
import { deletePropertyAction } from "@/lib/actions";

export function DeletePropertyButton({ propertyId }: { propertyId: string }) {
  const [pending, start] = useTransition();

  return (
    <button
      type="button"
      disabled={pending}
      onClick={() => {
        if (!confirm("Delete this property? Rooms will be hidden too.")) return;
        start(() => {
          void deletePropertyAction(propertyId);
        });
      }}
      className="rounded-md border border-destructive/40 px-3 py-2 text-sm text-destructive hover:bg-destructive/10 disabled:opacity-50"
    >
      {pending ? "Deleting…" : "Delete property"}
    </button>
  );
}
