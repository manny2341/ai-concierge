"use client";

import { useActionState, useState } from "react";
import { updateScoringConfigAction } from "@/lib/actions";
import { ErrorBanner, SubmitButton } from "@/components/forms/AuthCard";
import type { ActionState } from "@/lib/actions";
import type { ScoringWeights } from "@/lib/api";

const LABELS: Record<keyof ScoringWeights, { label: string; help: string }> = {
  budget: {
    label: "Budget",
    help: "How much price matters. Hard filter excludes rooms >30% over budget.",
  },
  room_type: {
    label: "Room type",
    help: "Studio vs en-suite vs shared. Compatible types score partially.",
  },
  facilities: {
    label: "Facilities",
    help: "Fraction of requested facilities present in the room.",
  },
  location: {
    label: "Location",
    help: "How well the property's city/area matches the guest's stated area.",
  },
  availability: {
    label: "Availability",
    help: "Whether the room's booking window includes the guest's move-in month.",
  },
  lifestyle: {
    label: "Lifestyle",
    help: "Match on qualitative signals like quiet / social / study-focused.",
  },
};

export function ScoringForm({ initial }: { initial: ScoringWeights }) {
  const [state, formAction, pending] = useActionState<ActionState, FormData>(
    updateScoringConfigAction,
    null,
  );
  const [weights, setWeights] = useState<ScoringWeights>(initial);

  const sum = Object.values(weights).reduce((a, b) => a + b, 0);

  return (
    <form action={formAction} className="space-y-5 rounded-lg border border-border bg-background p-6">
      <ErrorBanner message={state?.error} />

      {(Object.keys(LABELS) as (keyof ScoringWeights)[]).map((k) => (
        <div key={k} className="space-y-1">
          <div className="flex items-center justify-between">
            <label htmlFor={k} className="text-sm font-medium">
              {LABELS[k].label}
            </label>
            <span className="font-mono text-xs text-muted-foreground">
              {(weights[k] * 100).toFixed(0)}%
            </span>
          </div>
          <input
            id={k}
            name={k}
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={weights[k]}
            onChange={(e) =>
              setWeights((prev) => ({ ...prev, [k]: Number(e.target.value) }))
            }
            className="w-full"
          />
          <p className="text-[11px] text-muted-foreground">{LABELS[k].help}</p>
        </div>
      ))}

      <div className="flex items-center justify-between border-t border-border pt-3 text-xs text-muted-foreground">
        <span>
          Sum = {(sum * 100).toFixed(0)}% (auto-normalised on save)
        </span>
      </div>

      <SubmitButton pending={pending}>Save weights</SubmitButton>
    </form>
  );
}
