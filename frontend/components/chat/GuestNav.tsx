import Link from "next/link";

export function GuestNav({
  slug,
  tenantName,
  active,
}: {
  slug: string;
  tenantName: string;
  active: "chat" | "rooms";
}) {
  return (
    <header className="motion-enter mb-6 flex flex-wrap items-center justify-between gap-4 border-b border-black/10 pb-4">
      <Link href={`/c/${slug}`} className="min-w-0">
        <div className="text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
          AI concierge
        </div>
        <div className="truncate text-lg font-semibold tracking-tight">{tenantName}</div>
      </Link>
      <nav
        aria-label="Guest navigation"
        className="flex items-center gap-1 rounded-full bg-white/70 p-1"
      >
        <Link
          href={`/c/${slug}/rooms`}
          aria-current={active === "rooms" ? "page" : undefined}
          className={`rounded-full px-4 py-2 text-xs font-medium transition-colors ${
            active === "rooms" ? "bg-black text-white" : "hover:bg-black/5"
          }`}
        >
          Browse rooms
        </Link>
        <Link
          href={`/c/${slug}`}
          aria-current={active === "chat" ? "page" : undefined}
          className={`rounded-full px-4 py-2 text-xs font-medium transition-colors ${
            active === "chat" ? "bg-black text-white" : "hover:bg-black/5"
          }`}
        >
          Ask concierge
        </Link>
      </nav>
    </header>
  );
}
