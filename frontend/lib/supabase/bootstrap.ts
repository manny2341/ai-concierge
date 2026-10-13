import { apiFetch, type UserJson } from "@/lib/api";

export async function bootstrapSupabaseUser(
  accessToken: string,
  profile: { full_name?: string | null; workspace_name?: string | null } = {},
): Promise<UserJson> {
  return apiFetch<UserJson>("/auth/bootstrap", {
    method: "POST",
    token: accessToken,
    body: JSON.stringify(profile),
  });
}

export async function acceptSupabaseInvite(
  accessToken: string,
  token: string,
  fullName?: string | null,
): Promise<UserJson> {
  return apiFetch<UserJson>("/invites/accept-authenticated", {
    method: "POST",
    token: accessToken,
    body: JSON.stringify({ token, full_name: fullName ?? null }),
  });
}
