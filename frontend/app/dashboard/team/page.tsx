import { apiFetch, type MemberJson } from "@/lib/api";
import { requireSession } from "@/lib/session";
import { InviteForm } from "./invite-form";

export default async function TeamPage() {
  const session = await requireSession();
  const members = await apiFetch<MemberJson[]>("/tenants/current/members", {
    token: session.token,
  });
  const me = members.find((m) => m.user_id === session.user.id);
  const canInvite = me?.role === "owner";

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Team</h1>
        <p className="text-sm text-muted-foreground">Members of your workspace.</p>
      </div>

      <div className="overflow-hidden rounded-lg border border-border bg-background">
        <table className="w-full text-sm">
          <thead className="bg-secondary/50 text-left text-xs uppercase tracking-wide text-muted-foreground">
            <tr>
              <th className="px-4 py-2">Email</th>
              <th className="px-4 py-2">Name</th>
              <th className="px-4 py-2">Role</th>
              <th className="px-4 py-2">Joined</th>
            </tr>
          </thead>
          <tbody>
            {members.map((m) => (
              <tr key={m.user_id} className="border-t border-border">
                <td className="px-4 py-3">{m.email}</td>
                <td className="px-4 py-3 text-muted-foreground">{m.full_name ?? "—"}</td>
                <td className="px-4 py-3">
                  <span className="rounded-full border border-border px-2 py-0.5 text-xs uppercase tracking-wide">
                    {m.role}
                  </span>
                </td>
                <td className="px-4 py-3 text-muted-foreground">
                  {new Date(m.joined_at).toLocaleDateString()}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {canInvite ? (
        <div className="rounded-lg border border-border bg-background p-6">
          <h2 className="mb-2 font-semibold">Invite a teammate</h2>
          <p className="mb-4 text-sm text-muted-foreground">
            Create a secure invite link, then copy and send it to your teammate. Links expire after
            seven days.
          </p>
          <InviteForm />
        </div>
      ) : (
        <div className="rounded-lg border border-dashed border-border p-4 text-sm text-muted-foreground">
          Only owners can invite new members.
        </div>
      )}
    </div>
  );
}
