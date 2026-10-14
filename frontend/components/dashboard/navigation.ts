export const DASHBOARD_NAV = [
  { href: "/dashboard", label: "Overview", icon: "📊" },
  { href: "/dashboard/analytics", label: "Analytics", icon: "📈" },
  { href: "/dashboard/properties", label: "Properties", icon: "🏘️" },
  { href: "/dashboard/conversations", label: "Conversations", icon: "💬" },
  { href: "/dashboard/viewings", label: "Viewings", icon: "📅" },
  { href: "/dashboard/team", label: "Team", icon: "👥" },
  { href: "/dashboard/billing", label: "Billing", icon: "💳" },
  { href: "/dashboard/settings/scoring", label: "Scoring", icon: "⚙️" },
  { href: "/dashboard/settings/embed", label: "Embed", icon: "🔗" },
] as const;

export function isActiveDashboardRoute(pathname: string, href: string): boolean {
  if (href === "/dashboard") return pathname === href;
  return pathname === href || pathname.startsWith(`${href}/`);
}
