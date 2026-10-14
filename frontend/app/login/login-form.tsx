"use client";

import Link from "next/link";
import { useActionState } from "react";
import { AuthCard, ErrorBanner, Field, SubmitButton } from "@/components/forms/AuthCard";
import type { ActionState } from "@/lib/actions";

export function LoginForm({
  action,
  initialError,
}: {
  action: (state: ActionState, form: FormData) => Promise<ActionState>;
  initialError?: string;
}) {
  const [state, formAction, pending] = useActionState<ActionState, FormData>(action, null);

  return (
    <AuthCard
      title="Log in"
      subtitle="Welcome back to your AI concierge dashboard."
      footer={
        <>
          Don&apos;t have an account?{" "}
          <Link href="/signup" className="underline">
            Sign up
          </Link>
        </>
      }
    >
      <form action={formAction} className="space-y-4">
        <ErrorBanner message={state?.error ?? initialError} />
        <Field label="Email" name="email" type="email" autoComplete="email" />
        <Field label="Password" name="password" type="password" autoComplete="current-password" />
        <div className="text-right">
          <Link href="/forgot-password" className="text-sm underline underline-offset-4">
            Forgot password?
          </Link>
        </div>
        <SubmitButton pending={pending}>Log in</SubmitButton>
      </form>
    </AuthCard>
  );
}
