"use client";

import { useActionState } from "react";
import { createInviteAction } from "@/lib/actions";
import { ErrorBanner, Field, SubmitButton } from "@/components/forms/AuthCard";
import type { ActionState } from "@/lib/actions";

export function InviteForm() {
  const [state, formAction, pending] = useActionState<ActionState, FormData>(
    createInviteAction,
    null,
  );

  return (
    <form action={formAction} className="space-y-4">
      <ErrorBanner message={state?.error} />
      {state?.inviteToken && (
        <div className="rounded-md border border-primary/30 bg-primary/5 p-3 text-sm">
          <div className="font-medium">Invite created</div>
          <div className="text-muted-foreground">Share this link with them:</div>
          <div className="mt-1 break-all rounded bg-background px-2 py-1 font-mono text-xs">
            {typeof window !== "undefined" ? window.location.origin : ""}
            /accept-invite/{state.inviteToken}
          </div>
        </div>
      )}
      <Field label="Email" name="email" type="email" placeholder="teammate@example.com" />
      <label className="block">
        <span className="mb-1.5 block text-sm font-medium">Role</span>
        <select
          name="role"
          defaultValue="manager"
          className="block h-10 w-full rounded-md border border-input bg-background px-3 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/40"
        >
          <option value="manager">Manager (can edit)</option>
          <option value="viewer">Viewer (read-only)</option>
        </select>
      </label>
      <SubmitButton pending={pending}>Create invite</SubmitButton>
    </form>
  );
}
