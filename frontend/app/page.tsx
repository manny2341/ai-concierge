import Link from "next/link";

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

export default async function HomePage() {
  const health = await fetchBackendHealth();

  return (
    <main className="min-h-screen">
      <section className="container flex flex-col items-start gap-6 py-24 md:py-32">
        <div className="inline-flex items-center gap-2 rounded-full border border-border bg-secondary px-3 py-1 text-xs text-secondary-foreground">
          <span
            className={`h-2 w-2 rounded-full ${
              health?.status === "ok" ? "bg-green-500" : "bg-red-500"
            }`}
          />
          Backend {health?.status ?? "unreachable"}
        </div>

        <h1 className="text-4xl font-bold tracking-tight md:text-6xl">
          AI Concierge for property businesses.
        </h1>

        <p className="max-w-2xl text-lg text-muted-foreground">
          Turn every enquiry into a booking. An AI assistant that understands your rooms, matches
          guests to the right one, answers policy questions, and schedules viewings — 24/7.
        </p>

        <div className="flex flex-wrap gap-3 pt-2">
          <Link
            href="/signup"
            className="inline-flex h-10 items-center rounded-md bg-primary px-5 text-sm font-medium text-primary-foreground hover:opacity-90"
          >
            Start free trial
          </Link>
          <Link
            href="/c/demo"
            className="inline-flex h-10 items-center rounded-md border border-border px-5 text-sm font-medium hover:bg-secondary"
          >
            Try the demo chat
          </Link>
        </div>

        <div className="flex flex-wrap items-center gap-3 pt-6 text-xs text-muted-foreground">
          <Link href="/login" className="underline hover:text-foreground">
            Already have an account? Log in
          </Link>
          <span aria-hidden>·</span>
          <span>MVP v0.1 · all 10 phases complete</span>
        </div>

        <div className="mt-12 grid w-full max-w-4xl gap-3 md:grid-cols-3">
          <Card
            title="For guests"
            body="Chat instead of filling forms. Get matched to rooms that actually fit — quiet floor, gym, budget, all of it."
          />
          <Card
            title="For property owners"
            body="Every enquiry captured, every preference logged, every viewing scheduled. See conversion in real time."
          />
          <Card
            title="For pilots"
            body="Sign up in 30 seconds. Add a property, upload house rules, share your chat URL with prospects."
          />
        </div>

        <div className="mt-16 w-full max-w-4xl">
          <div className="mb-6">
            <p className="text-xs font-semibold uppercase tracking-wider text-primary">Pricing</p>
            <h2 className="mt-2 text-3xl font-bold">Simple monthly plans</h2>
            <p className="mt-2 text-sm text-muted-foreground">
              Start with a free trial, then choose the capacity that fits your portfolio.
            </p>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <PricingCard
              name="Starter"
              price="£79"
              description="1 property · 250 rooms · 2 team members · 2,000 AI chats"
            />
            <PricingCard
              name="Growth"
              price="£199"
              description="5 properties · unlimited rooms · 10 team members · 10,000 AI chats"
              featured
            />
          </div>
        </div>
      </section>
    </main>
  );
}

function PricingCard({
  name,
  price,
  description,
  featured = false,
}: {
  name: string;
  price: string;
  description: string;
  featured?: boolean;
}) {
  return (
    <div
      className={`rounded-xl border bg-background p-6 ${
        featured ? "border-primary ring-1 ring-primary" : "border-border"
      }`}
    >
      <div className="text-lg font-semibold">{name}</div>
      <div className="mt-3">
        <span className="text-3xl font-bold">{price}</span>
        <span className="text-sm text-muted-foreground"> / month</span>
      </div>
      <p className="mt-3 text-sm text-muted-foreground">{description}</p>
      <Link
        href="/signup"
        className="mt-5 inline-flex h-10 items-center rounded-md bg-primary px-5 text-sm font-medium text-primary-foreground hover:opacity-90"
      >
        Start free trial
      </Link>
    </div>
  );
}

function Card({ title, body }: { title: string; body: string }) {
  return (
    <div className="rounded-lg border border-border bg-background/60 p-4">
      <div className="mb-1 text-sm font-semibold">{title}</div>
      <p className="text-sm text-muted-foreground">{body}</p>
    </div>
  );
}
