import Link from "next/link";

const NAV = [
  { href: "/dashboard", label: "Overview", icon: "📊" },
  { href: "/dashboard/analytics", label: "Analytics", icon: "📈" },
  { href: "/dashboard/properties", label: "Properties", icon: "🏘️" },
  { href: "/dashboard/conversations", label: "Conversations", icon: "💬" },
  { href: "/dashboard/viewings", label: "Viewings", icon: "📅" },
  { href: "/dashboard/team", label: "Team", icon: "👥" },
  { href: "/dashboard/settings/scoring", label: "Scoring", icon: "⚙️" },
];

export function Sidebar({ tenantName }: { tenantName: string }) {
  return (
    <aside className="hidden w-60 shrink-0 border-r border-border bg-secondary/30 md:block">
      <div className="border-b border-border px-4 py-4">
        <div className="text-xs uppercase tracking-wide text-muted-foreground">Workspace</div>
        <div className="mt-1 truncate font-semibold">{tenantName}</div>
      </div>
      <nav className="space-y-1 p-2">
        {NAV.map((n) => (
          <Link
            key={n.href}
            href={n.stub ? "#" : n.href}
            className={`flex items-center gap-2 rounded-md px-3 py-2 text-sm hover:bg-secondary ${
              n.stub ? "text-muted-foreground" : ""
            }`}
          >
            <span aria-hidden>{n.icon}</span>
            <span>{n.label}</span>
            {n.stub && <span className="ml-auto text-xs">soon</span>}
          </Link>
        ))}
      </nav>
    </aside>
  );
}
