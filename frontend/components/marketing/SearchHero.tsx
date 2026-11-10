"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { ArrowUpRight, Check, Search, Sparkles } from "lucide-react";

const promptIdeas = [
  "A quiet studio under £1,100",
  "An accessible room near transport",
  "A bright room for September",
] as const;

export function SearchHero({ isHealthy }: { isHealthy: boolean }) {
  const router = useRouter();
  const [request, setRequest] = useState("");

  function openConcierge(prompt: string) {
    const value = prompt.trim();
    if (!value) return;
    router.push(`/c/steady-manor?prompt=${encodeURIComponent(value)}`);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    openConcierge(request);
  }

  return (
    <section className="relative overflow-hidden bg-[#102a22] text-[#f6f1e7]">
      <div className="grid min-h-[780px] lg:grid-cols-[0.92fr_1.08fr]">
        <div className="relative z-10 flex flex-col justify-between border-b border-white/15 p-5 sm:p-8 lg:border-b-0 lg:border-r lg:p-10 xl:p-14">
          <div className="motion-enter flex items-center gap-3 text-xs text-white/60">
            <span
              className={`h-2 w-2 rounded-full ${isHealthy ? "motion-status bg-[#b48a57]" : "bg-white/25"}`}
            />
            <span>{isHealthy ? "The concierge is ready" : "AI property concierge"}</span>
          </div>

          <div className="py-12 sm:py-16">
            <h1 className="motion-enter motion-enter-delay-1 max-w-[780px] text-[clamp(3.9rem,7.5vw,8rem)] font-medium leading-[0.88] tracking-[-0.072em]">
              Tell us what you need. Meet the right room.
            </h1>
            <p className="motion-enter motion-enter-delay-2 mt-7 max-w-xl text-base leading-7 text-white/65 sm:text-lg">
              Ask naturally. AI Concierge searches real property information, explains each match,
              and helps you arrange the next step.
            </p>

            <form
              onSubmit={submit}
              className="motion-enter motion-enter-delay-2 mt-9 rounded-[1.5rem] border border-white/10 bg-[#f6f1e7] p-3 text-[#101512] shadow-[0_28px_80px_rgba(3,18,14,0.34)] sm:p-4"
            >
              <label htmlFor="guest-room-request" className="sr-only">
                Describe the room you want
              </label>
              <div className="flex items-center gap-3">
                <Search className="ml-2 h-5 w-5 shrink-0 text-[#102a22]/45" aria-hidden="true" />
                <input
                  id="guest-room-request"
                  value={request}
                  onChange={(event) => setRequest(event.target.value)}
                  placeholder="Describe the room you want…"
                  className="min-h-14 min-w-0 flex-1 bg-transparent px-1 text-sm text-[#101512] outline-none placeholder:text-[#102a22]/45 sm:text-base"
                />
                <button
                  type="submit"
                  disabled={!request.trim()}
                  className="inline-flex min-h-12 shrink-0 items-center gap-2 rounded-xl bg-[#1e4a3c] px-4 text-xs font-medium text-white transition-colors hover:bg-[#102a22] disabled:cursor-not-allowed disabled:opacity-35 sm:px-5"
                >
                  <span className="hidden sm:inline">Find rooms</span>
                  <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                </button>
              </div>
              <div className="mt-3 border-t border-[#102a22]/10 pt-3">
                <p className="px-2 text-[10px] text-[#102a22]/50">Popular requests</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {promptIdeas.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => setRequest(prompt)}
                      className="rounded-full border border-[#102a22]/10 bg-[#e5dfd3] px-3 py-2 text-left text-[11px] text-[#102a22]/70 transition-colors hover:border-[#1e4a3c] hover:bg-white hover:text-[#102a22] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            </form>

            <div className="motion-enter motion-enter-delay-3 mt-5 flex flex-wrap items-center gap-x-5 gap-y-2 text-[11px] text-white/55">
              <span className="inline-flex items-center gap-1.5">
                <Check className="h-3.5 w-3.5 text-[#b48a57]" aria-hidden="true" />
                No account needed for the demo
              </span>
              <Link
                href="/signup"
                className="font-medium text-white underline decoration-[#b48a57] underline-offset-4"
              >
                Create a property workspace
              </Link>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3 border-t border-white/15 pt-5 text-[11px] leading-4 text-white/50">
            <span>Real room photos</span>
            <span>Visible match reasons</span>
            <span>Human follow-up</span>
          </div>
        </div>

        <div className="relative min-h-[680px] overflow-hidden bg-[#9c8b77] lg:min-h-[780px]">
          <Image
            src="/concierge-lounge.webp"
            alt="A bright contemporary room used in the AI Concierge property demo"
            fill
            priority
            sizes="(min-width: 1024px) 55vw, 100vw"
            className="motion-image-drift object-cover object-[64%_center]"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-[#071c16]/80 via-transparent to-[#102a22]/10" />

          <div className="motion-enter motion-enter-delay-2 bg-[#fffdf8]/88 absolute left-4 right-4 top-4 flex items-center justify-between rounded-2xl border border-white/35 px-4 py-3 text-xs text-[#17140f] backdrop-blur-md sm:left-8 sm:right-8 sm:top-8">
            <span className="inline-flex items-center gap-2 font-medium">
              <Sparkles className="h-4 w-4 text-[#b48a57]" aria-hidden="true" />
              Example match from Steady Manor
            </span>
            <span className="text-black/45">Room data verified</span>
          </div>

          <div className="motion-enter motion-enter-delay-3 absolute bottom-5 left-5 right-5 overflow-hidden rounded-[1.6rem] border border-white/30 bg-[#fffdf8]/95 shadow-[0_30px_90px_rgba(23,20,15,0.3)] backdrop-blur-md sm:bottom-8 sm:left-8 sm:right-8">
            <div className="grid sm:grid-cols-[1fr_auto]">
              <div className="p-5 sm:p-6">
                <div className="flex items-start justify-between gap-4 sm:block">
                  <div>
                    <p className="text-[10px] text-black/40">South House</p>
                    <h2 className="mt-1 text-2xl font-semibold tracking-[-0.035em]">
                      South House Studio
                    </h2>
                  </div>
                  <span className="rounded-full bg-[#1e4a3c] px-3 py-1.5 text-xs font-semibold text-white sm:hidden">
                    92% fit
                  </span>
                </div>
                <p className="mt-4 max-w-xl text-sm leading-6 text-black/55">
                  A quiet private studio within budget, with the requested facilities and a short
                  walk to transport.
                </p>
                <div className="mt-5 flex flex-wrap gap-2 text-[10px]">
                  {["Budget aligned", "Private studio", "Transport nearby"].map((factor) => (
                    <span
                      key={factor}
                      className="inline-flex items-center gap-1 rounded-full border border-[#102a22]/10 bg-[#e5dfd3] px-2.5 py-1.5 text-[#102a22]/70"
                    >
                      <Check className="h-3 w-3 text-[#1e4a3c]" aria-hidden="true" />
                      {factor}
                    </span>
                  ))}
                </div>
              </div>

              <div className="flex items-end justify-between gap-5 border-t border-[#102a22]/10 bg-[#dfe7df] p-5 sm:w-48 sm:flex-col sm:items-stretch sm:border-l sm:border-t-0 sm:p-6">
                <div>
                  <span className="hidden w-fit rounded-full bg-[#1e4a3c] px-3 py-1.5 text-xs font-semibold text-white sm:block">
                    92% fit
                  </span>
                  <p className="mt-3 text-2xl font-semibold tracking-tight">£1,095</p>
                  <p className="text-[10px] text-black/45">per month</p>
                </div>
                <Link
                  href="/c/steady-manor?prompt=Tell%20me%20why%20South%20House%20Studio%20fits"
                  className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-[#1e4a3c] px-4 text-xs font-medium text-white hover:bg-[#102a22]"
                >
                  Ask why
                  <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
