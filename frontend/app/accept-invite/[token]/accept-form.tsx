"use client";

import { useActionState } from "react";
import { acceptInviteAction } from "@/lib/actions";
import {
  AuthCard,
  ErrorBanner,
  Field,
  SubmitButton,
  SuccessBanner,
} from "@/components/forms/AuthCard";
import type { ActionState } from "@/lib/actions";

export function AcceptForm({
  token,
  email,
  role,
}: {
  token: string;
  email: string;
  role: string;
}) {
  const bound = acceptInviteAction.bind(null, token);
  const [state, formAction, pending] = useActionState<ActionState, FormData>(bound, null);

  return (
    <AuthCard
      title="Join the workspace"
      subtitle={`You've been invited as ${role} (${email}). Set a password to accept.`}
    >
      <form action={formAction} className="space-y-4">
        <ErrorBanner message={state?.error} />
        <SuccessBanner message={state?.message} />
        <Field
          label="Your name"
          name="full_name"
          required={false}
          autoComplete="name"
        />
        <Field
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          placeholder="Min 8 chars"
        />
        <SubmitButton pending={pending}>Accept invite</SubmitButton>
      </form>
    </AuthCard>
  );
}
