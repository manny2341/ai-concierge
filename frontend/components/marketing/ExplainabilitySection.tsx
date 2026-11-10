const demoFactors = [
  { label: "Budget", value: 100 },
  { label: "Room type", value: 100 },
  { label: "Facilities", value: 75 },
  { label: "Move-in timing", value: 100 },
];

const principles = [
  {
    number: "01",
    title: "Fit, not certainty",
    body: "A match percentage measures alignment with the preferences a guest shared. It is never presented as a probability or a promise.",
  },
  {
    number: "02",
    title: "Evidence in view",
    body: "Guests can open the factors behind a room suggestion, while grounded answers name the property documents that were used.",
  },
  {
    number: "03",
    title: "A visible boundary",
    body: "The interface says when the guest is speaking with AI, warns that it can make mistakes, and keeps a human handoff one click away.",
  },
];

export function ExplainabilitySection() {
  return (
    <section
      id="explainability"
      className="border-t border-[#102a22]/15 bg-[#cbd5cb] px-3 py-16 sm:px-5 sm:py-24"
    >
      <div className="motion-reveal mx-auto max-w-[1500px]">
        <div className="grid gap-8 border-b border-black/15 pb-10 lg:grid-cols-[1fr_0.72fr] lg:items-end">
          <div>
            <p className="text-xs uppercase tracking-[0.2em] text-black/50">
              [ Explainability built in ]
            </p>
            <h2 className="mt-5 max-w-4xl text-5xl font-medium leading-[0.92] tracking-[-0.055em] sm:text-7xl">
              No black box between a guest and a decision.
            </h2>
          </div>
          <p className="max-w-xl text-sm leading-6 text-black/60 lg:justify-self-end">
            Every recommendation separates the result from the reason. Guests can see what matched,
            which property knowledge supported an answer, and when they should confirm with a human.
          </p>
        </div>

        <div className="grid border-x border-b border-[#102a22]/15 bg-[#f6f1e7] xl:grid-cols-[0.82fr_1.18fr]">
          <div className="grid sm:grid-cols-3 xl:grid-cols-1">
            {principles.map((principle) => (
              <article
                key={principle.number}
                className="motion-card border-b border-black/15 p-6 last:border-b-0 sm:border-b-0 sm:border-r sm:last:border-r-0 xl:border-b xl:border-r-0 xl:p-8 xl:last:border-b-0"
              >
                <div className="flex items-start justify-between gap-6">
                  <h3 className="text-xl font-medium tracking-[-0.03em]">{principle.title}</h3>
                  <span className="text-[10px] tracking-[0.18em] text-black/35">
                    [{principle.number}]
                  </span>
                </div>
                <p className="mt-5 text-sm leading-6 text-black/55">{principle.body}</p>
              </article>
            ))}
          </div>

          <div className="bg-[#071c16] p-4 text-[#f6f1e7] sm:p-8 lg:p-10">
            <div className="flex items-center justify-between border-b border-white/15 pb-4 text-[10px] uppercase tracking-[0.16em] text-white/50">
              <span>Guest explanation</span>
              <span className="flex items-center gap-2 text-[#c9d8ca]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#b48a57]" />
                Grounded
              </span>
            </div>

            <div className="grid gap-4 py-6 lg:grid-cols-[0.9fr_1.1fr]">
              <div className="rounded-[1.5rem] rounded-tl-sm bg-[#15382e] p-5">
                <p className="text-sm leading-6 text-white/90">
                  Quiet hours run from 10 PM to 7 AM. Service animals are welcome, even though pets
                  are not normally permitted.
                </p>
                <div className="mt-5 border-t border-white/10 pt-4">
                  <p className="text-[9px] uppercase tracking-[0.16em] text-white/40">
                    Property sources used
                  </p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    <span className="rounded-full border border-white/15 px-3 py-1.5 text-[10px] text-white/65">
                      House rules
                    </span>
                    <span className="rounded-full border border-white/15 px-3 py-1.5 text-[10px] text-white/65">
                      Accessibility policy
                    </span>
                  </div>
                </div>
              </div>

              <div className="rounded-[1.5rem] bg-[#f6f1e7] p-5 text-[#101512]">
                <div className="flex items-start justify-between gap-4 border-b border-black/10 pb-4">
                  <div>
                    <p className="text-[9px] uppercase tracking-[0.16em] text-black/45">
                      South House Studio
                    </p>
                    <p className="mt-1 text-xl font-medium">Why this match</p>
                  </div>
                  <span className="rounded-full bg-[#d6e2d7] px-3 py-2 text-xs font-semibold text-[#1e4a3c]">
                    92% fit
                  </span>
                </div>
                <p className="mt-4 text-[11px] leading-4 text-black/50">
                  Based on the criteria shared in this conversation. This is a fit score, not an AI
                  confidence score.
                </p>
                <div className="mt-5 space-y-3">
                  {demoFactors.map((factor) => (
                    <div key={factor.label}>
                      <div className="mb-1.5 flex justify-between text-[10px]">
                        <span>{factor.label}</span>
                        <span className="tabular-nums text-black/45">{factor.value}%</span>
                      </div>
                      <div className="h-1.5 overflow-hidden rounded-full bg-black/10">
                        <div
                          className="h-full rounded-full bg-[#1e4a3c]"
                          style={{ width: `${factor.value}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="flex flex-col gap-4 border-t border-white/15 pt-5 text-xs text-white/55 sm:flex-row sm:items-center sm:justify-between">
              <p>Need confirmation from the property team?</p>
              <span className="w-fit border border-white/30 px-4 py-3 uppercase tracking-[0.14em] text-white">
                Talk to a person ↗
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
