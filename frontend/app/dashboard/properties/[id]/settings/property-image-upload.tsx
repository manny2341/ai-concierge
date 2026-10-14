"use client";

import { useActionState } from "react";
import { ErrorBanner, SubmitButton, SuccessBanner } from "@/components/forms/AuthCard";
import { uploadPropertyImageAction, type ActionState } from "@/lib/actions";

export function PropertyImageUpload({ propertyId }: { propertyId: string }) {
  const action = uploadPropertyImageAction.bind(null, propertyId);
  const [state, formAction, pending] = useActionState<ActionState, FormData>(action, null);

  return (
    <form action={formAction} className="space-y-3">
      <ErrorBanner message={state?.error} />
      <SuccessBanner message={state?.message} />
      <label className="block">
        <span className="mb-1.5 block text-sm font-medium">Upload property photo</span>
        <input
          name="file"
          type="file"
          accept="image/jpeg,image/png,image/webp,image/gif"
          required
          className="block w-full rounded-md border border-input bg-background px-3 py-2 text-sm file:mr-3 file:rounded file:border-0 file:bg-primary file:px-3 file:py-1 file:text-primary-foreground"
        />
        <span className="mt-1 block text-xs text-muted-foreground">
          Use a real exterior or communal-space photo. It will be labelled as a property image so
          guests do not mistake it for the exact room. JPG, PNG, WebP or GIF · max 8 MB.
        </span>
      </label>
      <SubmitButton pending={pending}>Upload property photo</SubmitButton>
    </form>
  );
}
