import Image from "next/image";
import Link from "next/link";
import { ExplainabilitySection } from "@/components/marketing/ExplainabilitySection";
import { PropertyExperienceCard } from "@/components/marketing/PropertyExperienceCard";

async function fetchBackendHealth(): Promise<{ status: string } | null> {
  const backend = process.env.BACKEND_URL ?? "http://localhost:8000";
  try {
    const res = await fetch(`${backend}/api/v1/health/live`, { cache: "no-store" });
    if (!res.ok) return null;
    return (await res.json()) as { status: string };
  } catch {
    return null;
  }
}

const journey = [
  {
    step: "01",
    title: "Understand",
    body: "Answers grounded in your live room data, property details, and uploaded policies.",
  },
  {
    step: "02",
    title: "Match",
    body: "Turns a natural conversation into practical preferences and suitable room suggestions.",
  },
  {
    step: "03",
    title: "Convert",
    body: "Captures the enquiry, offers the next step, and helps move the guest towards a viewing.",
  },
];

const plans = [
  {
    name: "Starter",
    price: "£79",
    description: "For a focused property team launching its first AI concierge.",
    features: ["1 property", "Up to 250 rooms", "2 team members", "2,000 AI chats / month"],
  },
  {
    name: "Growth",
    price: "£199",
    description: "For operators ready to extend the same guest experience across a portfolio.",
    features: [
      "Up to 5 properties",
      "Unlimited rooms",
      "10 team members",
      "10,000 AI chats / month",
    ],
    featured: true,
  },
  {
    name: "Enterprise",
    price: "£500",
    description: "For larger portfolios that need more capacity and hands-on support.",
    features: [
      "Up to 20 properties",
      "Unlimited rooms",
      "25 team members",
      "30,000 AI chats / month",
    ],
  },
];

export default async function HomePage() {
  const health = await fetchBackendHealth();
  const isHealthy = health?.status === "ok";

  return (
    <main className="overflow-hidden bg-[#e9e1cf] text-[#11110f]">
      <div className="stone-surface min-h-screen px-3 py-3 sm:px-5 sm:py-5">
        <div className="mx-auto max-w-[1500px] border border-black/15 bg-[#f3eedf]">
          <header className="motion-enter grid grid-cols-2 items-start gap-6 border-b border-black/15 px-5 py-5 sm:px-8 lg:grid-cols-[1fr_auto_1fr] lg:px-10">
            <Link
              href="/"
              aria-label="AI Concierge home"
              className="relative block h-8 w-40 overflow-hidden sm:w-44"
            >
              <Image
                src="/branding/ai-concierge-logo.png"
                alt=""
                width={2172}
                height={724}
                priority
                sizes="(min-width: 640px) 176px, 160px"
                className="absolute left-0 top-1/2 h-auto w-full -translate-y-1/2"
              />
            </Link>
            <nav className="hidden items-center gap-8 text-xs uppercase tracking-[0.14em] lg:flex">
              <a href="#experience" className="transition-opacity hover:opacity-50">
                Experience
              </a>
              <a href="#how-it-works" className="transition-opacity hover:opacity-50">
                How it works
              </a>
              <a href="#explainability" className="transition-opacity hover:opacity-50">
                Transparency
              </a>
              <a href="#pricing" className="transition-opacity hover:opacity-50">
                Pricing
              </a>
            </nav>
            <div className="flex items-center justify-end gap-3">
              <Link
                href="/login"
                className="hidden px-2 py-3 text-xs uppercase tracking-[0.14em] transition-opacity hover:opacity-50 sm:inline-flex"
              >
                Log in
              </Link>
              <Link
                href="/signup"
                className="inline-flex min-h-11 items-center bg-black px-4 text-xs uppercase tracking-[0.14em] text-white transition-colors hover:bg-[#3f4934]"
              >
                Start free
              </Link>
            </div>
          </header>

          <section className="relative isolate min-h-[840px] overflow-hidden">
            <Image
              src="/concierge-lounge.webp"
              alt="A warm contemporary property lounge"
              fill
              priority
              sizes="100vw"
              className="motion-image-drift -z-20 object-cover object-[62%_center]"
            />
            <div className="absolute inset-0 -z-10 bg-[linear-gradient(90deg,rgba(243,238,223,0.98)_0%,rgba(243,238,223,0.95)_32%,rgba(243,238,223,0.42)_58%,rgba(18,15,12,0.18)_100%)]" />
            <div className="absolute inset-x-0 bottom-0 -z-10 h-64 bg-gradient-to-t from-[#1d1915]/90 to-transparent" />

            <div className="grid min-h-[840px] lg:grid-cols-[0.78fr_1.22fr]">
              <div className="relative z-10 flex flex-col justify-between p-5 sm:p-8 lg:p-10">
                <div className="motion-enter motion-enter-delay-1 flex items-center gap-3 text-[10px] uppercase tracking-[0.18em]">
                  <span
                    className={`h-2 w-2 rounded-full ${isHealthy ? "motion-status bg-[#69795b]" : "bg-black/30"}`}
                  />
                  <span>{isHealthy ? "Platform online" : "AI property concierge"}</span>
                </div>

                <div className="py-16 lg:py-20">
                  <p className="motion-enter motion-enter-delay-1 mb-7 text-xs uppercase tracking-[0.2em] text-black/55">
                    [ AI property assistant ]
                  </p>
                  <h1 className="max-w-[740px] text-[clamp(4.4rem,8.5vw,9rem)] leading-[0.78] tracking-[-0.075em]">
                    <span className="motion-enter motion-enter-delay-1 block text-[0.55em] font-medium uppercase tracking-[-0.055em]">
                      The right
                    </span>
                    <span className="motion-enter motion-enter-delay-2 block font-serif font-normal italic tracking-[-0.055em]">
                      room,
                    </span>
                    <span className="motion-enter motion-enter-delay-3 block font-medium uppercase">
                      found faster.
                    </span>
                  </h1>
                  <p className="motion-enter motion-enter-delay-3 mt-9 max-w-md text-base leading-7 text-black/65 sm:text-lg">
                    Give every guest a room-aware concierge that can explain the fit, show the real
                    space, and move a confident decision towards a viewing.
                  </p>
                  <div className="motion-enter motion-enter-delay-3 mt-9 flex flex-wrap gap-3">
                    <Link
                      href="/signup"
                      className="inline-flex min-h-12 items-center rounded-full bg-[#2a211c] px-7 text-xs uppercase tracking-[0.15em] text-white transition-colors hover:bg-[#6f5444]"
                    >
                      Start free trial
                    </Link>
                    <Link
                      href="/c/steady-manor"
                      className="inline-flex min-h-12 items-center rounded-full border border-black/35 bg-[#f3eedf]/35 px-7 text-xs uppercase tracking-[0.15em] backdrop-blur transition-colors hover:bg-black hover:text-white"
                    >
                      Try the live demo
                    </Link>
                  </div>
                </div>

                <div className="motion-enter motion-enter-delay-3 grid grid-cols-3 gap-4 border-t border-black/15 pt-5 text-[10px] uppercase leading-4 tracking-[0.12em] text-black/55">
                  <span>Exact room media</span>
                  <span>Explainable matches</span>
                  <span>Viewing handoff</span>
                </div>
              </div>

              <div className="relative z-10 flex items-center p-4 pb-40 sm:p-8 sm:pb-40 lg:p-10 lg:pb-40">
                <PropertyExperienceCard />
              </div>
            </div>

            <div className="absolute bottom-0 left-0 right-0 z-20 grid grid-cols-[0.42fr_1fr] text-[#f7f3e8] sm:grid-cols-[0.9fr_0.55fr_1fr]">
              <div className="hidden rounded-tr-[3rem] bg-[#9c7964]/95 px-8 py-7 backdrop-blur sm:block">
                <p className="text-[10px] uppercase tracking-[0.18em] text-white/60">
                  [ Property truth ]
                </p>
                <p className="mt-2 max-w-xs text-xl leading-tight">
                  Real property data. Real room context.
                </p>
              </div>
              <div className="border-t border-white/20 bg-black/35 px-3 py-5 text-center backdrop-blur sm:border-l sm:px-8 sm:py-7">
                <p className="font-serif text-4xl italic">24/7</p>
                <p className="mt-1 text-[9px] uppercase tracking-[0.16em] text-white/55">
                  Guest response
                </p>
              </div>
              <div className="border-l border-t border-white/20 bg-black/35 px-4 py-5 backdrop-blur sm:px-8 sm:py-7">
                <p className="text-lg uppercase leading-tight tracking-[-0.02em] sm:text-2xl">
                  Combine human hospitality with instant property knowledge.
                </p>
                <a
                  href="#experience"
                  className="mt-4 inline-flex text-[10px] uppercase tracking-[0.16em] underline underline-offset-4"
                >
                  See how it works
                </a>
              </div>
            </div>
          </section>
        </div>
      </div>

      <section id="experience" className="border-y border-black/15 bg-[#151512] text-[#f3eedf]">
        <div className="motion-reveal mx-auto grid max-w-[1500px] lg:grid-cols-[0.7fr_1.3fr]">
          <div className="flex min-h-[430px] flex-col justify-between border-b border-white/15 p-6 sm:p-10 lg:border-b-0 lg:border-r">
            <p className="text-xs uppercase tracking-[0.2em] text-white/50">[ The experience ]</p>
            <div>
              <p className="font-serif text-3xl leading-tight sm:text-5xl">
                Hospitality at the speed of a message.
              </p>
              <p className="mt-6 max-w-md text-sm leading-6 text-white/55">
                Guests ask naturally. Your concierge responds with the specificity of someone who
                knows the building, the inventory, and what should happen next.
              </p>
            </div>
          </div>

          <div className="grid sm:grid-cols-3">
            {journey.map((item) => (
              <article
                key={item.step}
                className="motion-card group flex min-h-[360px] flex-col justify-between border-b border-white/15 p-6 last:border-b-0 sm:border-b-0 sm:border-r sm:p-8 sm:last:border-r-0"
              >
                <span className="text-xs tracking-[0.18em] text-white/40">[{item.step}]</span>
                <div>
                  <div className="mb-7 h-px w-10 bg-white/40 transition-all duration-300 group-hover:w-20" />
                  <h2 className="text-2xl font-medium tracking-[-0.03em]">{item.title}</h2>
                  <p className="mt-4 text-sm leading-6 text-white/55">{item.body}</p>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      <ExplainabilitySection />

      <section id="how-it-works" className="stone-surface px-3 py-16 sm:px-5 sm:py-24">
        <div className="motion-reveal mx-auto max-w-[1500px]">
          <div className="mb-10 grid items-end gap-6 sm:grid-cols-2">
            <div>
              <p className="text-xs uppercase tracking-[0.2em] text-black/50">[ Operator view ]</p>
              <h2 className="mt-5 max-w-2xl text-4xl font-medium leading-none tracking-[-0.045em] sm:text-6xl">
                One clear place to turn interest into action.
              </h2>
            </div>
            <p className="max-w-lg text-sm leading-6 text-black/60 sm:justify-self-end">
              Add property details, rooms, facilities, and policy documents. AI Concierge uses that
              source material to answer accurately while your team follows the conversations that
              matter.
            </p>
          </div>

          <div className="grid border border-black/15 bg-[#f3eedf] lg:grid-cols-[1.35fr_0.65fr]">
            <div className="relative min-h-[560px] overflow-hidden border-b border-black/15 lg:border-b-0 lg:border-r">
              <Image
                src="/concierge-lounge.webp"
                alt="Refined property reception interior"
                fill
                sizes="(min-width: 1024px) 68vw, 100vw"
                className="motion-image-drift object-cover object-[68%_center]"
              />
              <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 to-transparent p-6 pt-28 text-white sm:p-9 sm:pt-36">
                <p className="text-[10px] uppercase tracking-[0.18em] text-white/60">
                  [ Property knowledge ]
                </p>
                <p className="mt-3 max-w-lg text-2xl leading-tight tracking-[-0.02em] sm:text-3xl">
                  The detail of your best team member, available for every enquiry.
                </p>
              </div>
            </div>

            <div className="flex flex-col justify-between p-6 sm:p-9">
              <div>
                <div className="flex items-center justify-between border-b border-black/15 pb-4 text-[10px] uppercase tracking-[0.16em]">
                  <span>Conversation 0842</span>
                  <span className="text-[#5d704d]">Qualified</span>
                </div>
                <div className="space-y-7 py-8">
                  <Detail label="Guest needs" value="Quiet studio · September · £1,100 pcm" />
                  <Detail label="Best match" value="Studio 4.12 · South House" />
                  <Detail label="Questions answered" value="Pets · deposit · walk to campus" />
                  <Detail label="Next step" value="Viewing requested · Thursday 15:30" />
                </div>
              </div>
              <div className="border-t border-black/15 pt-6">
                <p className="text-sm leading-6 text-black/60">
                  Your team sees the guest context, recommendation, and outcome without reading a
                  long thread from scratch.
                </p>
                <Link
                  href="/signup"
                  className="motion-arrow mt-6 inline-flex min-h-11 items-center justify-between gap-8 border border-black px-5 text-xs uppercase tracking-[0.14em] transition-colors hover:bg-black hover:text-white"
                >
                  Build your workspace
                  <span data-motion-arrow aria-hidden>
                    ↗
                  </span>
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section
        id="pricing"
        className="border-t border-black/15 bg-[#f3eedf] px-5 py-16 sm:px-8 sm:py-24"
      >
        <div className="motion-reveal mx-auto max-w-[1500px]">
          <div className="grid gap-8 border-b border-black/15 pb-10 sm:grid-cols-2 sm:items-end">
            <div>
              <p className="text-xs uppercase tracking-[0.2em] text-black/50">[ Monthly plans ]</p>
              <h2 className="mt-5 text-5xl font-medium leading-none tracking-[-0.05em] sm:text-7xl">
                Start small.
                <br />
                Stay personal.
              </h2>
            </div>
            <p className="max-w-md text-sm leading-6 text-black/60 sm:justify-self-end">
              Begin with a free trial. Upgrade when the concierge is ready to serve your live
              portfolio. Plans are billed monthly and managed securely through Stripe.
            </p>
          </div>

          <div className="grid lg:grid-cols-3">
            {plans.map((plan) => (
              <article
                key={plan.name}
                className={`motion-card relative flex min-h-[500px] flex-col justify-between border-b border-black/15 p-6 sm:p-10 lg:border-b-0 lg:border-r lg:last:border-r-0 ${
                  plan.featured ? "bg-[#ded4b9]" : "bg-[#f3eedf]"
                }`}
              >
                {plan.featured ? (
                  <span className="absolute right-6 top-6 bg-black px-3 py-2 text-[10px] uppercase tracking-[0.16em] text-white sm:right-10 sm:top-10">
                    Portfolio plan
                  </span>
                ) : null}
                <div>
                  <p className="font-serif text-3xl">{plan.name}</p>
                  <div className="mt-8 flex items-end gap-2">
                    <span className="text-7xl font-medium tracking-[-0.07em] sm:text-8xl">
                      {plan.price}
                    </span>
                    <span className="pb-3 text-xs uppercase tracking-[0.15em] text-black/50">
                      / month
                    </span>
                  </div>
                  <p className="mt-7 max-w-md text-sm leading-6 text-black/60">
                    {plan.description}
                  </p>
                </div>
                <div>
                  <ul className="grid gap-3 border-t border-black/15 py-7 text-xs uppercase tracking-[0.11em] sm:grid-cols-2">
                    {plan.features.map((feature) => (
                      <li key={feature} className="flex items-center gap-2">
                        <span aria-hidden>↗</span>
                        {feature}
                      </li>
                    ))}
                  </ul>
                  <Link
                    href="/signup"
                    className="motion-arrow inline-flex min-h-12 w-full items-center justify-between bg-black px-5 text-xs uppercase tracking-[0.15em] text-white transition-colors hover:bg-[#3f4934]"
                  >
                    Start free trial
                    <span data-motion-arrow aria-hidden>
                      ↗
                    </span>
                  </Link>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      <footer className="bg-black px-5 py-8 text-[#f3eedf] sm:px-8">
        <div className="mx-auto grid max-w-[1500px] gap-12 sm:grid-cols-2 sm:items-end">
          <div>
            <p className="font-serif text-4xl">AI Concierge</p>
            <p className="mt-3 max-w-sm text-sm leading-6 text-white/50">
              A more thoughtful first response for every property enquiry.
            </p>
          </div>
          <div className="flex flex-wrap gap-x-7 gap-y-3 text-[10px] uppercase tracking-[0.16em] sm:justify-end">
            <Link href="/c/steady-manor" className="hover:text-white/50">
              Demo
            </Link>
            <Link href="/login" className="hover:text-white/50">
              Log in
            </Link>
            <Link href="/signup" className="hover:text-white/50">
              Start free
            </Link>
          </div>
        </div>
      </footer>
    </main>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid gap-2 border-b border-black/10 pb-5">
      <span className="text-[10px] uppercase tracking-[0.16em] text-black/45">{label}</span>
      <span className="text-sm leading-5">{value}</span>
    </div>
  );
}
