import Image from "next/image";
import Link from "next/link";
import { ExplainabilitySection } from "@/components/marketing/ExplainabilitySection";
import { PropertyExperienceCard } from "@/components/marketing/PropertyExperienceCard";
import { SearchHero } from "@/components/marketing/SearchHero";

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
    <main className="overflow-hidden bg-[#d8d4cb] text-[#101512]">
      <div className="marketing-stone min-h-screen px-3 py-3 sm:px-5 sm:py-5">
        <div className="mx-auto max-w-[1500px] border border-[#102a22]/20 bg-[#102a22]">
          <header className="motion-enter grid grid-cols-2 items-start gap-6 border-b border-white/15 px-5 py-5 text-[#f6f1e7] sm:px-8 lg:grid-cols-[1fr_auto_1fr] lg:px-10">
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
                className="absolute left-0 top-1/2 h-auto w-full -translate-y-1/2 brightness-0 invert"
              />
            </Link>
            <nav className="hidden items-center gap-8 text-xs uppercase tracking-[0.14em] lg:flex">
              <a href="#experience" className="transition-colors hover:text-[#d6b27d]">
                Experience
              </a>
              <a href="#how-it-works" className="transition-colors hover:text-[#d6b27d]">
                How it works
              </a>
              <a href="#explainability" className="transition-colors hover:text-[#d6b27d]">
                Transparency
              </a>
              <a href="#pricing" className="transition-colors hover:text-[#d6b27d]">
                Pricing
              </a>
            </nav>
            <div className="flex items-center justify-end gap-3">
              <Link
                href="/login"
                className="hidden px-2 py-3 text-xs uppercase tracking-[0.14em] transition-colors hover:text-[#d6b27d] sm:inline-flex"
              >
                Log in
              </Link>
              <Link
                href="/signup"
                className="inline-flex min-h-11 items-center bg-[#b48a57] px-4 text-xs uppercase tracking-[0.14em] text-[#071c16] transition-colors hover:bg-[#d6b27d]"
              >
                Start free
              </Link>
            </div>
          </header>

          <SearchHero isHealthy={isHealthy} />
        </div>
      </div>

      <section id="experience" className="border-y border-black/15 bg-[#071c16] text-[#f6f1e7]">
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

      <section id="room-tour" className="marketing-stone px-3 py-16 sm:px-5 sm:py-24">
        <div className="mx-auto max-w-[1500px]">
          <div className="mb-10 grid items-end gap-6 lg:grid-cols-[1fr_0.65fr]">
            <h2 className="max-w-4xl text-5xl font-medium leading-[0.95] tracking-[-0.055em] sm:text-7xl">
              See the real space before you arrange the viewing.
            </h2>
            <p className="max-w-lg text-sm leading-6 text-black/60 lg:justify-self-end">
              Exact room photos remain separate from shared property images. Guests can compare
              perspectives, understand the match, and then ask the property team to confirm what
              matters.
            </p>
          </div>
          <PropertyExperienceCard />
        </div>
      </section>

      <ExplainabilitySection />

      <section id="how-it-works" className="marketing-stone px-3 py-16 sm:px-5 sm:py-24">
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

          <div className="grid border border-[#102a22]/15 bg-[#f6f1e7] lg:grid-cols-[1.35fr_0.65fr]">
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
                  <span className="text-[#1e4a3c]">Qualified</span>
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
                  className="motion-arrow mt-6 inline-flex min-h-11 items-center justify-between gap-8 border border-[#1e4a3c] bg-[#1e4a3c] px-5 text-xs uppercase tracking-[0.14em] text-white transition-colors hover:bg-[#102a22]"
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
        className="border-t border-[#102a22]/15 bg-[#f6f1e7] px-5 py-16 sm:px-8 sm:py-24"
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
                  plan.featured ? "bg-[#cbd5cb]" : "bg-[#f6f1e7]"
                }`}
              >
                {plan.featured ? (
                  <span className="absolute right-6 top-6 bg-[#1e4a3c] px-3 py-2 text-[10px] uppercase tracking-[0.16em] text-white sm:right-10 sm:top-10">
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
                    className="motion-arrow inline-flex min-h-12 w-full items-center justify-between bg-[#1e4a3c] px-5 text-xs uppercase tracking-[0.15em] text-white transition-colors hover:bg-[#102a22]"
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

      <footer className="bg-[#071c16] px-5 py-8 text-[#f6f1e7] sm:px-8">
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
