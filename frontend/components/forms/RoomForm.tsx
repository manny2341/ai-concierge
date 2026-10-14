"use client";

import { useActionState } from "react";
import { ErrorBanner, Field, SubmitButton } from "@/components/forms/AuthCard";
import type { ActionState } from "@/lib/actions";
import type { FacilityJson, RoomJson } from "@/lib/api";

type Initial = Partial<RoomJson>;

export function RoomForm({
  action,
  facilities,
  initial,
  submitLabel,
}: {
  action: (state: ActionState, form: FormData) => Promise<ActionState>;
  facilities: FacilityJson[];
  initial?: Initial;
  submitLabel: string;
}) {
  const [state, formAction, pending] = useActionState<ActionState, FormData>(action, null);
  const selected = new Set(initial?.facility_ids ?? []);
  const grouped = groupBy(facilities, (f) => f.category ?? "other");

  return (
    <form
      action={formAction}
      className="space-y-5 rounded-lg border border-border bg-background p-6"
    >
      <ErrorBanner message={state?.error} />

      <div className="grid gap-4 md:grid-cols-2">
        <Field
          label="Room name"
          name="name"
          placeholder="Room 204"
          defaultValue={initial?.name ?? ""}
        />
        <label className="block">
          <span className="mb-1.5 block text-sm font-medium">Type</span>
          <select
            name="room_type"
            defaultValue={initial?.room_type ?? "studio"}
            className="block h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
          >
            <option value="single">Single</option>
            <option value="double">Double</option>
            <option value="studio">Studio</option>
            <option value="en_suite">En-suite</option>
            <option value="shared">Shared</option>
            <option value="1_bed">1 bed flat</option>
            <option value="2_bed">2 bed flat</option>
            <option value="3_bed">3 bed flat</option>
          </select>
        </label>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Field
          label="Price"
          name="price_amount"
          type="number"
          placeholder="149.00"
          defaultValue={initial?.price_amount ?? ""}
        />
        <label className="block">
          <span className="mb-1.5 block text-sm font-medium">Currency</span>
          <input
            name="price_currency"
            defaultValue={initial?.price_currency ?? "GBP"}
            className="block h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
          />
        </label>
        <label className="block">
          <span className="mb-1.5 block text-sm font-medium">Period</span>
          <select
            name="price_period"
            defaultValue={initial?.price_period ?? "week"}
            className="block h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
          >
            <option value="week">per week</option>
            <option value="month">per month</option>
            <option value="night">per night</option>
          </select>
        </label>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Field
          label="Size (m²)"
          name="size_sqm"
          type="number"
          required={false}
          defaultValue={initial?.size_sqm ?? ""}
        />
        <Field
          label="Floor"
          name="floor"
          type="number"
          required={false}
          defaultValue={initial?.floor?.toString() ?? ""}
        />
        <label className="mt-6 flex items-center gap-2">
          <input
            name="is_available"
            type="checkbox"
            defaultChecked={initial?.is_available ?? true}
            className="h-4 w-4 rounded border-input"
          />
          <span className="text-sm">Available for booking</span>
        </label>
      </div>

      <div>
        <div className="mb-2 text-sm font-medium">Availability window</div>
        <p className="mb-3 text-sm text-muted-foreground">
          Optional dates help the concierge recommend rooms that match a guest&apos;s move-in plans.
        </p>
        <div className="grid gap-4 md:grid-cols-2">
          <Field
            label="Available from"
            name="available_from"
            type="date"
            required={false}
            defaultValue={initial?.available_from ?? ""}
          />
          <Field
            label="Available until"
            name="available_until"
            type="date"
            required={false}
            defaultValue={initial?.available_until ?? ""}
          />
        </div>
      </div>

      <label className="block">
        <span className="mb-1.5 block text-sm font-medium">Description</span>
        <textarea
          name="description"
          rows={3}
          defaultValue={initial?.description ?? ""}
          className="block w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
          placeholder="What makes this room stand out?"
        />
      </label>

      <div>
        <div className="mb-2 text-sm font-medium">Facilities</div>
        <div className="space-y-3 rounded-md border border-border p-4">
          {Object.entries(grouped).map(([cat, items]) => (
            <div key={cat}>
              <div className="mb-1 text-xs uppercase tracking-wide text-muted-foreground">
                {cat}
              </div>
              <div className="grid gap-2 md:grid-cols-2">
                {items.map((f) => (
                  <label key={f.id} className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      name="facility_ids"
                      value={f.id}
                      defaultChecked={selected.has(f.id)}
                      className="h-4 w-4 rounded border-input"
                    />
                    <span>{f.label}</span>
                  </label>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      <SubmitButton pending={pending}>{submitLabel}</SubmitButton>
    </form>
  );
}

function groupBy<T, K extends string>(items: T[], key: (t: T) => K): Record<K, T[]> {
  return items.reduce(
    (acc, item) => {
      const k = key(item);
      (acc[k] ??= []).push(item);
      return acc;
    },
    {} as Record<K, T[]>,
  );
}
