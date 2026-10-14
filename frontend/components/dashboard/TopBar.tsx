"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { logoutAction } from "@/lib/actions";
import { DASHBOARD_NAV, isActiveDashboardRoute } from "./navigation";

export function TopBar({
  email,
  role,
  tenantName,
}: {
  email: string;
  role: string;
  tenantName: string;
}) {
  const pathname = usePathname();

  return (
    <header className="relative flex min-h-14 items-center justify-between gap-3 border-b border-border bg-background px-4 py-2 sm:px-6">
      <div className="min-w-0">
        <div className="truncate text-sm font-medium md:hidden">{tenantName}</div>
        <div className="hidden md:block">
          <span className="text-sm text-muted-foreground">Signed in as</span>{" "}
          <span className="text-sm font-medium">{email}</span>{" "}
          <span className="ml-2 rounded-full border border-border px-2 py-0.5 text-xs uppercase tracking-wide text-muted-foreground">
            {role}
          </span>
        </div>
      </div>
      <div className="flex items-center gap-2">
        <details className="group md:hidden">
          <summary className="cursor-pointer list-none rounded-md border border-border px-3 py-1.5 text-sm hover:bg-secondary">
            Menu
          </summary>
          <nav className="absolute left-3 right-3 top-[calc(100%+0.5rem)] z-40 grid gap-1 rounded-lg border border-border bg-background p-2 shadow-xl">
            {DASHBOARD_NAV.map((item) => {
              const active = isActiveDashboardRoute(pathname, item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={`flex items-center gap-2 rounded-md px-3 py-2 text-sm ${
                    active ? "bg-secondary font-medium" : "hover:bg-secondary"
                  }`}
                >
                  <span aria-hidden>{item.icon}</span>
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </details>
        <form action={logoutAction}>
          <button
            type="submit"
            className="rounded-md border border-border px-3 py-1.5 text-sm hover:bg-secondary"
          >
            Log out
          </button>
        </form>
      </div>
    </header>
  );
}
