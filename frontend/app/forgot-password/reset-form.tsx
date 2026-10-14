"use client";

import { useActionState } from "react";
import {
  AuthCard,
  ErrorBanner,
  Field,
  SubmitButton,
  SuccessBanner,
} from "@/components/forms/AuthCard";
import type { ActionState } from "@/lib/actions";

export function ForgotPasswordForm({
  action,
  footer,
  initialError,
}: {
  action: (state: ActionState, form: FormData) => Promise<ActionState>;
  footer: React.ReactNode;
  initialError?: string;
}) {
  const [state, formAction, pending] = useActionState<ActionState, FormData>(action, null);

  return (
    <AuthCard
      title="Reset your password"
      subtitle="We’ll email a secure link to the address connected to your workspace."
      footer={footer}
    >
      <form action={formAction} className="space-y-4">
        <ErrorBanner message={state?.error ?? initialError} />
        <SuccessBanner message={state?.message} />
        <Field label="Email" name="email" type="email" autoComplete="email" />
        <SubmitButton pending={pending}>Send reset link</SubmitButton>
      </form>
    </AuthCard>
  );
}
