"use client";

import { useActionState } from "react";
import { uploadRoomImageAction } from "@/lib/actions";
import { ErrorBanner, SubmitButton, SuccessBanner } from "@/components/forms/AuthCard";
import type { ActionState } from "@/lib/actions";

export function ImageUpload({
  propertyId,
  roomId,
  label = "Upload image",
  help = "JPG, PNG, WebP or GIF · max 8 MB",
  submitLabel = "Upload",
  cameraCapture = false,
}: {
  propertyId: string;
  roomId: string;
  label?: string;
  help?: string;
  submitLabel?: string;
  cameraCapture?: boolean;
}) {
  const bound = uploadRoomImageAction.bind(null, propertyId, roomId);
  const [state, formAction, pending] = useActionState<ActionState, FormData>(bound, null);

  return (
    <form action={formAction} className="space-y-3">
      <ErrorBanner message={state?.error} />
      <SuccessBanner message={state?.message} />
      <label className="block">
        <span className="mb-1.5 block text-sm font-medium">{label}</span>
        <input
          name="file"
          type="file"
          accept="image/jpeg,image/png,image/webp,image/gif"
          capture={cameraCapture ? "environment" : undefined}
          required
          className="block w-full rounded-md border border-input bg-background px-3 py-2 text-sm file:mr-3 file:rounded file:border-0 file:bg-primary file:px-3 file:py-1 file:text-primary-foreground"
        />
        <span className="mt-1 block text-xs text-muted-foreground">{help}</span>
      </label>
      <SubmitButton pending={pending}>{submitLabel}</SubmitButton>
    </form>
  );
}
