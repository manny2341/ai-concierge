import { redirect } from "next/navigation";
import { openBillingPortalAction, startCheckoutAction } from "@/lib/actions";
import { apiFetch, type BillingStatusJson, type MemberJson } from "@/lib/api";
import { readSession } from "@/lib/session";

const PLANS = [
  {
    id: "starter" as const,
    name: "Starter",
    price: "£79",
    description: "For one property team launching its first AI concierge.",
    features: ["1 property", "Up to 250 rooms", "2 team members", "2,000 AI chats / month"],
  },
  {
    id: "growth" as const,
    name: "Growth",
    price: "£199",
    description: "For growing operators running several properties.",
    features: [
      "Up to 5 properties",
      "Unlimited rooms",
      "10 team members",
      "10,000 AI chats / month",
    ],
  },
  {
    id: "enterprise" as const,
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

export default async function BillingPage({
  searchParams,
}: {
  searchParams: Promise<{ checkout?: string; error?: string }>;
}) {
  const session = await readSession();
  if (!session) redirect("/login");

  const [billing, members, params] = await Promise.all([
    apiFetch<BillingStatusJson>("/billing/status", { token: session.token }),
    apiFetch<MemberJson[]>("/tenants/current/members", { token: session.token }),
    searchParams,
  ]);
  const role = members.find((member) => member.user_id === session.user.id)?.role;
  const isOwner = role === "owner";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Billing</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Choose a monthly plan or manage your existing subscription securely through Stripe.
        </p>
      </div>

      {params.checkout === "success" ? (
        <Notice tone="success">Payment completed. Stripe is updating your workspace plan.</Notice>
      ) : null}
      {params.checkout === "cancelled" ? (
        <Notice tone="neutral">Checkout was cancelled. Your current plan was not changed.</Notice>
      ) : null}
      {params.error ? <Notice tone="error">{params.error}</Notice> : null}
      {!billing.configured ? (
        <Notice tone="neutral">
          Billing is ready in the application, but Stripe price credentials still need to be added
          by the operator.
        </Notice>
      ) : null}

      <div className="rounded-lg border border-border bg-background p-4 text-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-xs uppercase tracking-wide text-muted-foreground">
              Current plan
            </div>
            <div className="mt-1 text-lg font-semibold capitalize">{billing.plan}</div>
            <div className="text-xs capitalize text-muted-foreground">
              Subscription: {billing.subscription_status.replaceAll("_", " ")}
            </div>
          </div>
          {isOwner && billing.can_manage ? (
            <form action={openBillingPortalAction}>
              <button
                type="submit"
                className="rounded-md border border-border px-4 py-2 font-medium hover:bg-secondary"
              >
                Manage subscription
              </button>
            </form>
          ) : null}
        </div>
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        {PLANS.map((plan) => {
          const selected = billing.plan === plan.id;
          const checkout = startCheckoutAction.bind(null, plan.id);
          return (
            <section
              key={plan.id}
              className={`rounded-xl border bg-background p-6 ${
                selected ? "border-primary ring-1 ring-primary" : "border-border"
              }`}
            >
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h2 className="text-xl font-semibold">{plan.name}</h2>
                  <p className="mt-2 text-sm text-muted-foreground">{plan.description}</p>
                </div>
                {selected ? (
                  <span className="rounded-full bg-primary/10 px-2 py-1 text-xs font-medium text-primary">
                    Current
                  </span>
                ) : null}
              </div>
              <div className="mt-5">
                <span className="text-3xl font-bold">{plan.price}</span>
                <span className="text-sm text-muted-foreground"> / month</span>
              </div>
              <ul className="mt-5 space-y-2 text-sm">
                {plan.features.map((feature) => (
                  <li key={feature} className="flex gap-2">
                    <span aria-hidden className="text-primary">
                      ✓
                    </span>
                    <span>{feature}</span>
                  </li>
                ))}
              </ul>
              <form action={checkout} className="mt-6">
                <button
                  type="submit"
                  disabled={!isOwner || !billing.configured || selected}
                  className="w-full rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {selected
                    ? "Current plan"
                    : isOwner
                      ? `Choose ${plan.name}`
                      : "Owner access required"}
                </button>
              </form>
            </section>
          );
        })}
      </div>
    </div>
  );
}

function Notice({
  children,
  tone,
}: {
  children: React.ReactNode;
  tone: "success" | "error" | "neutral";
}) {
  const style = {
    success: "border-green-500/30 bg-green-500/10 text-green-700",
    error: "border-red-500/30 bg-red-500/10 text-red-700",
    neutral: "border-border bg-secondary/40 text-secondary-foreground",
  }[tone];
  return <div className={`rounded-md border px-4 py-3 text-sm ${style}`}>{children}</div>;
}
