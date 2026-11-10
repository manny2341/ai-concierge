"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowUpRight, Check, ChevronDown } from "lucide-react";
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
      <article className="overflow-hidden rounded-[1.5rem] border border-black/10 bg-[#fffdf8] shadow-[0_18px_50px_rgba(43,36,31,0.08)]">
        <div className="relative aspect-[4/3] overflow-hidden bg-[#e8e0d2]">
          {rec.hero_image_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={rec.hero_image_url}
              alt={rec.room_name}
              className="h-full w-full object-cover transition-transform duration-700 hover:scale-[1.025]"
            />
          ) : (
            <div className="grid h-full place-items-center px-8 text-center text-xs uppercase tracking-[0.16em] text-black/40">
              Property image coming soon
            </div>
          )}
          <div className="absolute inset-x-0 bottom-0 h-24 bg-gradient-to-t from-black/55 to-transparent" />
          <div className="absolute left-4 top-4 rounded-full border border-white/50 bg-[#fffdf8]/90 px-3 py-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-[#2b241f] backdrop-blur">
            Verified room
          </div>
          <div className="absolute bottom-4 right-4 rounded-full bg-[#74806d] px-3 py-1.5 text-xs font-semibold text-white shadow-sm">
            {match}% fit
          </div>
        </div>

        <div className="p-5">
          <div className="mb-4 flex items-start justify-between gap-4">
            <div>
              <p className="text-[10px] uppercase tracking-[0.15em] text-black/45">
                {rec.property_name}
              </p>
              <h3 className="mt-1 text-xl font-semibold tracking-[-0.025em] text-[#11100e]">
                {rec.room_name}
              </h3>
            </div>
            <div className="shrink-0 text-right">
              <div className="text-lg font-semibold tabular-nums text-[#11100e]">
                {symbol}
                {rec.price_amount}
              </div>
              <div className="text-[10px] uppercase tracking-[0.12em] text-black/45">
                per {rec.price_period}
              </div>
            </div>
          </div>

          {rec.top_facility_labels.length > 0 && (
            <div className="mb-4 flex flex-wrap gap-1.5">
              {rec.top_facility_labels.slice(0, 3).map((label) => (
                <span
                  key={label}
                  className="inline-flex items-center gap-1 rounded-full border border-black/10 bg-[#f3eedf] px-2.5 py-1 text-[10px] text-[#2b241f]"
                >
                  <Check className="h-3 w-3 text-[#74806d]" aria-hidden="true" />
                  {label}
                </span>
              ))}
            </div>
          )}

          <div className="mb-4 border-l-2 border-[#74806d] pl-3">
            <p className="text-xs leading-5 text-black/60">{rec.reasoning}</p>
          </div>

          <details className="group mb-5 rounded-xl border border-black/10 bg-white/55 px-3 py-2.5">
            <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-xs font-medium [&::-webkit-details-marker]:hidden">
              <span>Why this room fits</span>
              <ChevronDown
                className="h-4 w-4 text-black/45 transition-transform group-open:rotate-180"
                aria-hidden="true"
              />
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
                      <div className="h-1.5 overflow-hidden rounded-full bg-[#e7e0d4]">
                        <div
                          className="h-full rounded-full bg-[#74806d] transition-[width] duration-500"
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
              className="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-full border border-black/15 px-3 text-center text-xs font-medium text-[#2b241f] transition-colors hover:border-black/40 hover:bg-[#f3eedf]"
            >
              View room
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
            <button
              type="button"
              disabled={!canBook}
              onClick={() => setOpen(true)}
              className="min-h-11 rounded-full bg-[#2b241f] px-3 text-xs font-medium text-white transition-colors hover:bg-[#4a3d35] disabled:cursor-not-allowed disabled:opacity-50"
            >
              Request viewing
            </button>
          </div>
        </div>
      </article>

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
