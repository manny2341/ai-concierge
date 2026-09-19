import { apiFetch, type ScoringConfigJson } from "@/lib/api";
import { requireSession } from "@/lib/session";
import { ScoringForm } from "./scoring-form";

export const dynamic = "force-dynamic";

export default async function ScoringConfigPage() {
  const session = await requireSession();
  const config = await apiFetch<ScoringConfigJson>("/scoring-config", {
    token: session.token,
  });

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Scoring weights</h1>
        <p className="text-sm text-muted-foreground">
          Fine-tune how the AI ranks matches for your prospects. Weights re-normalise to 1.0 on save.
        </p>
      </div>

      <ScoringForm initial={config.weights} />

      <details className="rounded-lg border border-border bg-background p-4 text-sm">
        <summary className="cursor-pointer font-medium">How the score is computed</summary>
        <p className="mt-2 text-muted-foreground">
          Each candidate room is scored on six sub-scores in 0..1: budget match,
          room-type match, facilities overlap, location match, availability, and
          lifestyle overlap. The final score is the weighted average of these.
          A hard filter drops rooms whose price is more than 30% over budget.
        </p>
      </details>
    </div>
  );
}
