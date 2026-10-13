"use client";

import Link from "next/link";
import { useActionState } from "react";
import {
  AuthCard,
  ErrorBanner,
  Field,
  SubmitButton,
  SuccessBanner,
} from "@/components/forms/AuthCard";
import type { ActionState } from "@/lib/actions";

export function SignupForm({
  action,
}: {
  action: (state: ActionState, form: FormData) => Promise<ActionState>;
}) {
  const [state, formAction, pending] = useActionState<ActionState, FormData>(action, null);

  return (
    <AuthCard
      title="Create your workspace"
      subtitle="Sign up as the owner. You can invite teammates once you're in."
      footer={
        <>
          Already have an account? <Link href="/login" className="underline">Log in</Link>
        </>
      }
    >
      <form action={formAction} className="space-y-4">
        <ErrorBanner message={state?.error} />
        <SuccessBanner message={state?.message} />
        <Field label="Workspace name" name="workspace_name" placeholder="Steady Rooms Ltd" />
        <Field label="Your name" name="full_name" required={false} autoComplete="name" />
        <Field label="Email" name="email" type="email" autoComplete="email" />
        <Field label="Password" name="password" type="password" autoComplete="new-password" placeholder="Min 8 chars" />
        <SubmitButton pending={pending}>Create workspace</SubmitButton>
      </form>
    </AuthCard>
  );
}
