"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { DASHBOARD_NAV, isActiveDashboardRoute } from "./navigation";

export function Sidebar({ tenantName }: { tenantName: string }) {
  const pathname = usePathname();

  return (
    <aside className="hidden w-60 shrink-0 border-r border-border bg-secondary/30 md:block">
      <div className="border-b border-border px-4 py-4">
        <div className="text-xs uppercase tracking-wide text-muted-foreground">Workspace</div>
        <div className="mt-1 truncate font-semibold">{tenantName}</div>
      </div>
      <nav className="space-y-1 p-2">
        {DASHBOARD_NAV.map((n) => {
          const active = isActiveDashboardRoute(pathname, n.href);
          return (
            <Link
              key={n.href}
              href={n.href}
              aria-current={active ? "page" : undefined}
              className={`flex items-center gap-2 rounded-md px-3 py-2 text-sm transition-colors ${
                active ? "bg-secondary font-medium" : "hover:bg-secondary"
              }`}
            >
              <span aria-hidden>{n.icon}</span>
              <span>{n.label}</span>
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
