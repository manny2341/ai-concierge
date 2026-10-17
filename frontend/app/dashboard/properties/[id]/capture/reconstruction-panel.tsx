"use client";

import { useActionState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Box, Check, Clock3, Cpu, TriangleAlert } from "lucide-react";
import { ErrorBanner, SuccessBanner } from "@/components/forms/AuthCard";
import { startReconstructionAction, type ActionState } from "@/lib/actions";
import type { ReconstructionJobJson } from "@/lib/api";

const ACTIVE_STATUSES = new Set(["queued", "validating", "submitted", "processing"]);

const STATUS_COPY: Record<
  ReconstructionJobJson["status"],
  { label: string; detail: string }
> = {
  queued: {
    label: "Queued",
    detail: "The worker is waiting to inspect the capture package.",
  },
  validating: {
    label: "Validating capture",
    detail: "Checking room coverage and building the reconstruction manifest.",
  },
  awaiting_provider: {
    label: "Capture package ready",
    detail: "The verified source manifest is ready for a GPU reconstruction provider.",
  },
  submitted: {
    label: "Submitted to GPU",
    detail: "The reconstruction provider accepted the private processing job.",
  },
  processing: {
    label: "Building 3D preview",
    detail: "Camera positions and scene geometry are being reconstructed.",
  },
  ready: {
    label: "Private preview ready",
    detail: "Review the generated scene before it becomes visible to guests.",
  },
  failed: {
    label: "Needs attention",
    detail: "The job stopped before a preview could be produced.",
  },
};

export function ReconstructionPanel({
  propertyId,
  readyForReview,
  latestJob,
}: {
  propertyId: string;
  readyForReview: boolean;
  latestJob: ReconstructionJobJson | null;
}) {
  const action = startReconstructionAction.bind(null, propertyId);
  const [state, formAction, pending] = useActionState<ActionState, FormData>(action, null);
  const router = useRouter();

  useEffect(() => {
    if (!latestJob || !ACTIVE_STATUSES.has(latestJob.status)) return;
    const interval = window.setInterval(() => router.refresh(), 3000);
    return () => window.clearInterval(interval);
  }, [latestJob, router]);

  const statusCopy = latestJob ? STATUS_COPY[latestJob.status] : null;
  const canStart = readyForReview &&
    (!latestJob || latestJob.status === "failed" || latestJob.status === "ready");

  return (
    <section className="rounded-xl border border-border bg-foreground p-6 text-background">
      <div className="grid gap-6 md:grid-cols-[1fr_auto] md:items-center">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-background/60">
            <Box className="h-4 w-4" aria-hidden="true" />
            Reconstruction · step 2 of 3
          </div>
          <h2 className="mt-3 text-xl font-semibold">
            {statusCopy?.label ?? "Create the private 3D preview"}
          </h2>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-background/70">
            {statusCopy?.detail ??
              "Freeze the current capture set and prepare it for private GPU reconstruction."}
          </p>
          {latestJob?.error ? (
            <p className="mt-3 flex items-start gap-2 text-sm text-rose-200">
              <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              {latestJob.error}
            </p>
          ) : null}
          {latestJob?.status === "awaiting_provider" ? (
            <p className="mt-3 flex items-start gap-2 text-sm text-amber-100">
              <Cpu className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              The orchestration layer is working. A managed GPU adapter is the next connection;
              no guest-facing model has been invented or published.
            </p>
          ) : null}
          {latestJob ? (
            <p className="mt-4 flex items-center gap-2 text-xs text-background/55">
              {latestJob.status === "ready" ? (
                <Check className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <Clock3 className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              Job {latestJob.id.slice(0, 8)} · {latestJob.source_image_count} verified source
              photos
            </p>
          ) : null}
        </div>

        <div className="min-w-56">
          <ErrorBanner message={state?.error} />
          <SuccessBanner message={state?.message} />
          {latestJob?.status === "ready" && latestJob.asset_url ? (
            <a
              href={latestJob.asset_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-10 w-full items-center justify-center rounded-md bg-background px-4 text-sm font-semibold text-foreground hover:bg-background/90"
            >
              Review private preview
            </a>
          ) : (
            <form action={formAction}>
              <button
                type="submit"
                disabled={!canStart || pending}
                className="inline-flex h-10 w-full items-center justify-center rounded-md bg-background px-4 text-sm font-semibold text-foreground hover:bg-background/90 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {pending ? "Queueing…" : "Create private 3D preview"}
              </button>
            </form>
          )}
          {!readyForReview ? (
            <p className="mt-2 text-center text-xs text-background/55">
              Complete the photo coverage above first.
            </p>
          ) : null}
        </div>
      </div>
    </section>
  );
}
