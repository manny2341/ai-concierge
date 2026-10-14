import { redirect } from "next/navigation";
import { Sidebar } from "@/components/dashboard/Sidebar";
import { TopBar } from "@/components/dashboard/TopBar";
import { apiFetch, type MemberJson, type TenantJson } from "@/lib/api";
import { readSession } from "@/lib/session";

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const session = await readSession();
  if (!session) redirect("/login");

  const [tenant, members] = await Promise.all([
    apiFetch<TenantJson>("/tenants/current", { token: session.token }),
    apiFetch<MemberJson[]>("/tenants/current/members", { token: session.token }),
  ]);
  const me = members.find((m) => m.user_id === session.user.id);
  const role = me?.role ?? "member";

  return (
    <div className="flex min-h-screen">
      <Sidebar tenantName={tenant.name} />
      <div className="flex min-h-screen flex-1 flex-col">
        <TopBar email={session.user.email} role={role} tenantName={tenant.name} />
        <main className="flex-1 bg-secondary/20 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
