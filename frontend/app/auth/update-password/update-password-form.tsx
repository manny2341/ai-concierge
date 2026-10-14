"use client";

import { useActionState } from "react";
import { AuthCard, ErrorBanner, Field, SubmitButton } from "@/components/forms/AuthCard";
import type { ActionState } from "@/lib/actions";

export function UpdatePasswordForm({
  action,
}: {
  action: (state: ActionState, form: FormData) => Promise<ActionState>;
}) {
  const [state, formAction, pending] = useActionState<ActionState, FormData>(action, null);

  return (
    <AuthCard
      title="Choose a new password"
      subtitle="Use at least 8 characters and keep it unique to this account."
    >
      <form action={formAction} className="space-y-4">
        <ErrorBanner message={state?.error} />
        <Field label="New password" name="password" type="password" autoComplete="new-password" />
        <Field
          label="Confirm new password"
          name="password_confirmation"
          type="password"
          autoComplete="new-password"
        />
        <SubmitButton pending={pending}>Save new password</SubmitButton>
      </form>
    </AuthCard>
  );
}
