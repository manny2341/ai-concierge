"use client";

import { useActionState } from "react";
import { ErrorBanner, Field, SubmitButton, SuccessBanner } from "@/components/forms/AuthCard";
import type { ActionState } from "@/lib/actions";
import type { PropertyJson } from "@/lib/api";

export function PropertyForm({
  action,
  initial,
  submitLabel = "Create property",
}: {
  action: (state: ActionState, form: FormData) => Promise<ActionState>;
  initial?: Partial<PropertyJson>;
  submitLabel?: string;
}) {
  const [state, formAction, pending] = useActionState<ActionState, FormData>(action, null);

  return (
    <form
      action={formAction}
      className="space-y-4 rounded-lg border border-border bg-background p-6"
    >
      <ErrorBanner message={state?.error} />
      <SuccessBanner message={state?.message} />
      <Field
        label="Name"
        name="name"
        placeholder="Steady Manor Bradford"
        defaultValue={initial?.name ?? ""}
      />
      <label className="block">
        <span className="mb-1.5 block text-sm font-medium">Type</span>
        <select
          name="type"
          defaultValue={initial?.type ?? "student"}
          className="block h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
        >
          <option value="student">Student accommodation</option>
          <option value="hotel">Hotel</option>
          <option value="serviced_apt">Serviced apartments</option>
          <option value="residential">Residential letting</option>
        </select>
      </label>
      <Field
        label="Address"
        name="address_line1"
        required={false}
        placeholder="12 Manor Road"
        defaultValue={initial?.address_line1 ?? ""}
      />
      <div className="grid gap-4 md:grid-cols-2">
        <Field
          label="City"
          name="city"
          required={false}
          placeholder="Bradford"
          defaultValue={initial?.city ?? ""}
        />
        <Field
          label="Postcode"
          name="postcode"
          required={false}
          placeholder="BD7 1DP"
          defaultValue={initial?.postcode ?? ""}
        />
      </div>
      <label className="block">
        <span className="mb-1.5 block text-sm font-medium">Description</span>
        <textarea
          name="description"
          rows={4}
          defaultValue={initial?.description ?? ""}
          className="block w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
          placeholder="A short pitch guests would see."
        />
      </label>
      <SubmitButton pending={pending}>{submitLabel}</SubmitButton>
    </form>
  );
}
