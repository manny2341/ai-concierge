"use client";

import { useActionState } from "react";
import { ragSearchAction } from "@/lib/actions";
import { ErrorBanner, SubmitButton } from "@/components/forms/AuthCard";
import type { ActionState } from "@/lib/actions";

export function SearchPanel({ propertyId }: { propertyId: string }) {
  const bound = ragSearchAction.bind(null, propertyId);
  const [state, formAction, pending] = useActionState<ActionState, FormData>(bound, null);
  const chunks = state?.chunks ?? [];

  return (
    <div className="space-y-4">
      <form action={formAction} className="flex gap-2">
        <input
          name="q"
          placeholder='"what is the pet policy?"'
          required
          className="flex-1 rounded-md border border-input bg-background px-3 py-2 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/40"
        />
        <div className="w-32">
          <SubmitButton pending={pending}>Search</SubmitButton>
        </div>
      </form>
      <ErrorBanner message={state?.error} />

      {chunks.length > 0 && (
        <div className="space-y-3">
          {chunks.map((c) => (
            <div key={c.chunk_id} className="rounded-md border border-border p-4 text-sm">
              <div className="mb-1 flex items-center justify-between text-xs text-muted-foreground">
                <span>
                  <span className="font-medium text-foreground">{c.document_title}</span>{" "}
                  · chunk #{c.chunk_index + 1}
                </span>
                <span className="rounded bg-muted px-2 py-0.5">
                  score {(c.score * 100).toFixed(1)}%
                </span>
              </div>
              <p className="whitespace-pre-wrap text-foreground">
                {c.content.length > 400 ? c.content.slice(0, 400) + "…" : c.content}
              </p>
            </div>
          ))}
        </div>
      )}

      {state && chunks.length === 0 && !state.error && !pending && (
        <div className="rounded-md border border-dashed border-border p-4 text-sm text-muted-foreground">
          No results. Upload a document above, wait for status{" "}
          <span className="font-mono text-xs">ready</span>, then try again.
        </div>
      )}
    </div>
  );
}
