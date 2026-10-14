"use client";

import { useTransition } from "react";
import { updateConversationStatusAction } from "@/lib/actions";

export function HandoffActions({
  conversationId,
  status,
}: {
  conversationId: string;
  status: string;
}) {
  const [pending, startTransition] = useTransition();
  const resolved = status === "resolved";

  return (
    <button
      type="button"
      disabled={pending}
      onClick={() => {
        startTransition(() => {
          void updateConversationStatusAction(conversationId, resolved ? "active" : "resolved");
        });
      }}
      className="inline-flex h-9 items-center rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50"
    >
      {pending ? "Saving…" : resolved ? "Reopen conversation" : "Mark resolved"}
    </button>
  );
}
