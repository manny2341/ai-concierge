"use client";

import Image from "next/image";
import Link from "next/link";
import { useState } from "react";

const views = [
  {
    id: "photo",
    label: "Exact photo",
    eyebrow: "Verified property media",
    title: "See the room you are actually considering.",
    description:
      "Room photography stays separate from wider property images, so guests know what they are viewing.",
    status: "Exact room",
  },
  {
    id: "match",
    label: "Match",
    eyebrow: "Preference-led shortlist",
    title: "Understand why this room fits.",
    description:
      "Budget, room type, facilities, and location are translated into a clear, explainable recommendation.",
    status: "92% match",
  },
  {
    id: "tour",
    label: "Room tour",
    eyebrow: "Immersive gallery",
    title: "Explore the space before arranging a viewing.",
    description:
      "Guests can open a focused gallery, compare perspectives, and move directly to a viewing request.",
    status: "4 views",
  },
] as const;

const guestPrompts = [
  "Find a quiet studio",
  "Show rooms under £1,100",
  "I need an accessible room",
] as const;

export function PropertyExperienceCard() {
  const [activeView, setActiveView] = useState<(typeof views)[number]["id"]>("photo");
  const active = views.find((view) => view.id === activeView) ?? views[0];

  return (
    <div className="motion-enter motion-enter-delay-2 overflow-hidden rounded-[2.25rem] border border-white/70 bg-[#f8f5ed]/95 p-4 shadow-[0_35px_90px_rgba(33,25,18,0.24)] backdrop-blur sm:p-5 lg:rounded-[3rem] lg:p-6">
      <div
        className="flex flex-wrap items-center gap-2"
        role="group"
        aria-label="Guest room experience"
      >
        {views.map((view) => {
          const selected = activeView === view.id;
          return (
            <button
              key={view.id}
              type="button"
              aria-pressed={selected}
              onClick={() => setActiveView(view.id)}
              className={`min-h-10 rounded-full border px-4 text-[10px] font-medium uppercase tracking-[0.13em] transition-colors sm:text-xs ${
                selected
                  ? "border-[#2a211c] bg-[#2a211c] text-white"
                  : "border-black/20 bg-white/45 text-black/65 hover:border-black/50 hover:text-black"
              }`}
            >
              {view.label}
            </button>
          );
        })}
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-[0.8fr_1.2fr] lg:items-end">
        <div className="flex min-h-[230px] flex-col justify-between lg:min-h-[380px]">
          <div key={active.id} className="motion-gallery-image">
            <p className="text-[10px] uppercase tracking-[0.18em] text-black/45">
              [ {active.eyebrow} ]
            </p>
            <h2 className="mt-5 max-w-sm text-3xl font-medium leading-[1.02] tracking-[-0.045em] sm:text-4xl">
              {active.title}
            </h2>
            <p className="mt-5 max-w-sm text-sm leading-6 text-black/55">{active.description}</p>

            <div className="mt-7 border-t border-black/10 pt-4">
              <p className="text-[9px] font-semibold uppercase tracking-[0.15em] text-black/40">
                Try a guest request
              </p>
              <div className="mt-2 flex flex-wrap gap-2">
                {guestPrompts.map((prompt) => (
                  <Link
                    key={prompt}
                    href={`/c/steady-manor?prompt=${encodeURIComponent(prompt)}`}
                    className="rounded-full border border-black/15 bg-white/50 px-3 py-1.5 text-[10px] font-medium text-black/65 transition-colors hover:border-[#74806d] hover:bg-white hover:text-black"
                  >
                    {prompt} ↗
                  </Link>
                ))}
              </div>
            </div>
          </div>

          <Link
            href="/c/steady-manor/rooms"
            className="motion-arrow mt-8 inline-flex min-h-12 w-fit items-center gap-8 rounded-full bg-[#2a211c] px-5 text-[10px] uppercase tracking-[0.15em] text-white transition-colors hover:bg-[#6f5444]"
          >
            Explore guest rooms
            <span data-motion-arrow aria-hidden>
              ↗
            </span>
          </Link>
        </div>

        <div className="relative min-h-[320px] overflow-hidden rounded-[1.7rem] bg-[#c9b8a6] sm:min-h-[430px]">
          <Image
            src="/concierge-lounge.webp"
            alt="Property lounge used to demonstrate the guest room visual experience"
            fill
            sizes="(min-width: 1024px) 34vw, 90vw"
            className={`object-cover transition-[filter,transform] duration-700 ${
              active.id === "match"
                ? "scale-[1.04] saturate-[0.8]"
                : active.id === "tour"
                  ? "scale-[1.08]"
                  : "scale-100"
            }`}
          />
          <div className="absolute inset-0 bg-gradient-to-t from-black/55 via-transparent to-white/10" />

          <div className="absolute left-4 top-4 rounded-full border border-white/50 bg-[#f8f5ed]/90 px-3 py-2 text-[9px] uppercase tracking-[0.14em] backdrop-blur">
            {active.status}
          </div>

          <div className="absolute right-[18%] top-[24%] h-4 w-4 rounded-full border-[5px] border-white bg-[#a47d66] shadow-[0_0_0_8px_rgba(255,255,255,0.22)]" />
          <div className="absolute bottom-[31%] left-[22%] h-4 w-4 rounded-full border-[5px] border-white bg-[#a47d66] shadow-[0_0_0_8px_rgba(255,255,255,0.22)]" />

          <div className="absolute bottom-4 left-4 right-4 flex items-end justify-between gap-4 rounded-2xl border border-white/30 bg-black/35 p-4 text-white backdrop-blur-md">
            <div>
              <p className="text-[9px] uppercase tracking-[0.16em] text-white/60">Steady Manor</p>
              <p className="mt-1 text-lg font-medium">South House Studio</p>
            </div>
            <span
              className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-white text-lg text-black"
              aria-hidden
            >
              ▶
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
