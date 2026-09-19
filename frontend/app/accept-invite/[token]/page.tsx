import { notFound } from "next/navigation";
import { apiFetch, type InviteJson } from "@/lib/api";
import { AcceptForm } from "./accept-form";

export default async function AcceptInvitePage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = await params;
  let invite: InviteJson;
  try {
    invite = await apiFetch<InviteJson>(`/invites/lookup/${token}`);
  } catch {
    notFound();
  }

  return <AcceptForm token={token} email={invite.email} role={invite.role} />;
}
