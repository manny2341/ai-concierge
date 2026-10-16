"use client";

import Link from "next/link";
import { useState } from "react";
import type { RecommendationJson } from "@/lib/api";
import { ViewingModal } from "@/components/chat/ViewingModal";

const MATCH_FACTORS = [
  ["budget", "Budget"],
  ["room_type", "Room type"],
  ["facilities", "Facilities"],
  ["location", "Location"],
  ["availability", "Move-in timing"],
  ["lifestyle", "Lifestyle"],
] as const;

const CURRENCY_SYMBOL: Record<string, string> = {
  GBP: "£",
  USD: "$",
  EUR: "€",
};

export function RoomCard({
  rec,
  sessionId,
  sessionToken,
  tenantSlug,
}: {
  rec: RecommendationJson;
  sessionId?: string;
  sessionToken?: string;
  tenantSlug: string;
}) {
  const match = Math.round(rec.breakdown.total * 100);
  const symbol = CURRENCY_SYMBOL[rec.price_currency] ?? rec.price_currency + " ";
  const [open, setOpen] = useState(false);
  const canBook = Boolean(sessionId && sessionToken);
  const visibleFactors = MATCH_FACTORS.filter(
    ([key]) => !rec.assessed_factors || rec.assessed_factors.includes(key),
  );

  return (
    <>
      <div className="motion-card overflow-hidden rounded-lg border border-border bg-background shadow-sm">
        {rec.hero_image_url && (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={rec.hero_image_url}
            alt={rec.room_name}
            className="aspect-video w-full object-cover"
          />
        )}
        <div className="p-4">
          <div className="mb-2 flex items-start justify-between gap-3">
            <div>
              <div className="font-semibold">{rec.room_name}</div>
              <div className="text-xs text-muted-foreground">{rec.property_name}</div>
            </div>
            <div className="rounded-full bg-primary/10 px-2 py-1 text-xs font-semibold text-primary">
              {match}% match
            </div>
          </div>

          <div className="mb-3 text-sm">
            <span className="font-medium">
              {symbol}
              {rec.price_amount}
            </span>
            <span className="text-muted-foreground"> / {rec.price_period}</span>
          </div>

          {rec.top_facility_labels.length > 0 && (
            <div className="mb-3 flex flex-wrap gap-1">
              {rec.top_facility_labels.slice(0, 3).map((label) => (
                <span
                  key={label}
                  className="rounded-full bg-secondary px-2 py-0.5 text-[11px] text-secondary-foreground"
                >
                  {label}
                </span>
              ))}
            </div>
          )}

          <p className="mb-3 text-xs text-muted-foreground">{rec.reasoning}</p>

          <details className="group mb-4 border-y border-border py-3">
            <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-xs font-medium [&::-webkit-details-marker]:hidden">
              <span>Why this match</span>
              <span className="text-[10px] uppercase tracking-wide text-muted-foreground group-open:hidden">
                Show factors
              </span>
              <span className="hidden text-[10px] uppercase tracking-wide text-muted-foreground group-open:inline">
                Hide factors
              </span>
            </summary>
            <div className="pt-3">
              <p className="mb-3 text-[11px] leading-4 text-muted-foreground">
                This fit score compares the preferences shared in this chat with the property&apos;s
                room data. It is not an AI confidence score or a guarantee of availability.
              </p>
              <div className="space-y-2.5">
                {visibleFactors.map(([key, label]) => {
                  const value = Math.round(rec.breakdown[key] * 100);
                  return (
                    <div key={key}>
                      <div className="mb-1 flex items-center justify-between text-[10px]">
                        <span>{label}</span>
                        <span className="tabular-nums text-muted-foreground">{value}%</span>
                      </div>
                      <div className="h-1.5 overflow-hidden rounded-full bg-secondary">
                        <div
                          className="h-full rounded-full bg-primary transition-[width] duration-500"
                          style={{ width: `${value}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </details>

          <div className="grid grid-cols-2 gap-2">
            <Link
              href={`/c/${tenantSlug}/rooms/${rec.room_id}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-9 items-center justify-center rounded-md border border-border px-2 text-center text-xs font-medium hover:bg-secondary"
            >
              View room
            </Link>
            <button
              type="button"
              disabled={!canBook}
              onClick={() => setOpen(true)}
              className="min-h-9 rounded-md bg-primary px-2 text-xs font-medium text-primary-foreground hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Request viewing
            </button>
          </div>
        </div>
      </div>

      {open && sessionId && sessionToken && (
        <ViewingModal
          sessionId={sessionId}
          sessionToken={sessionToken}
          room={rec}
          onClose={() => setOpen(false)}
        />
      )}
    </>
  );
}
