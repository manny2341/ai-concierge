"use client";

import { useActionState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { ErrorBanner, SubmitButton } from "@/components/forms/AuthCard";
import type { ActionState } from "@/lib/actions";

export function UploadForm({
  propertyId,
  action,
}: {
  propertyId: string;
  action: (
    propertyId: string,
    state: ActionState,
    form: FormData,
  ) => Promise<ActionState>;
}) {
  const bound = action.bind(null, propertyId);
  const [state, formAction, pending] = useActionState<ActionState, FormData>(bound, null);
  const router = useRouter();

  useEffect(() => {
    // No error and not pending → likely just succeeded; refresh to pick up the new row.
    if (!state?.error && !pending) router.refresh();
  }, [state, pending, router]);

  return (
    <form action={formAction} className="space-y-3">
      <ErrorBanner message={state?.error} />
      <label className="block">
        <span className="mb-1.5 block text-sm font-medium">File</span>
        <input
          name="file"
          type="file"
          accept=".pdf,.docx,.txt,.md,application/pdf,text/plain,text/markdown,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          required
          className="block w-full rounded-md border border-input bg-background px-3 py-2 text-sm file:mr-3 file:rounded file:border-0 file:bg-primary file:px-3 file:py-1 file:text-primary-foreground"
        />
      </label>
      <SubmitButton pending={pending}>Upload &amp; ingest</SubmitButton>
    </form>
  );
}
