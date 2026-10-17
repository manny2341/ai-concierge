"use server";

import { redirect } from "next/navigation";
import { revalidatePath } from "next/cache";
import {
  apiFetch,
  ApiError,
  type AuthedResponse,
  type BillingUrlJson,
  type ChunkJson,
  type InviteJson,
  type PropertyJson,
  type ReconstructionJobJson,
  type RoomJson,
} from "@/lib/api";
import { clearSession, readSession, writeSession } from "@/lib/session";
import { acceptSupabaseInvite, bootstrapSupabaseUser } from "@/lib/supabase/bootstrap";
import { isSupabaseConfigured } from "@/lib/supabase/config";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export type ActionState = {
  error?: string;
  message?: string;
  inviteToken?: string;
  chunks?: ChunkJson[];
} | null;

export async function signupAction(_: ActionState, form: FormData): Promise<ActionState> {
  const body = {
    email: String(form.get("email") ?? "").trim(),
    password: String(form.get("password") ?? ""),
    full_name: String(form.get("full_name") ?? "").trim() || null,
    workspace_name: String(form.get("workspace_name") ?? "").trim(),
  };

  if (isSupabaseConfigured()) {
    const supabase = await createSupabaseServerClient();
    const appUrl = process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3001";
    const { data, error } = await supabase.auth.signUp({
      email: body.email,
      password: body.password,
      options: {
        data: {
          full_name: body.full_name,
          workspace_name: body.workspace_name,
        },
        emailRedirectTo: `${appUrl}/auth/confirm`,
      },
    });
    if (error) return { error: error.message };
    if (!data.session) {
      return {
        message: "Check your email to confirm your account, then continue to the dashboard.",
      };
    }
    try {
      await bootstrapSupabaseUser(data.session.access_token, {
        full_name: body.full_name,
        workspace_name: body.workspace_name,
      });
    } catch (e) {
      return { error: e instanceof ApiError ? e.message : "workspace setup failed" };
    }
    redirect("/dashboard");
  }

  try {
    const res = await apiFetch<AuthedResponse>("/auth/signup", {
      method: "POST",
      body: JSON.stringify(body),
    });
    await writeSession(res);
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "signup failed" };
  }
  redirect("/dashboard");
}

export async function loginAction(_: ActionState, form: FormData): Promise<ActionState> {
  const body = {
    email: String(form.get("email") ?? "").trim(),
    password: String(form.get("password") ?? ""),
  };

  if (isSupabaseConfigured()) {
    const supabase = await createSupabaseServerClient();
    const { data, error } = await supabase.auth.signInWithPassword(body);
    if (error) return { error: error.message };
    if (!data.session) return { error: "login did not create a session" };
    try {
      await bootstrapSupabaseUser(data.session.access_token);
    } catch (e) {
      return { error: e instanceof ApiError ? e.message : "account setup failed" };
    }
    redirect("/dashboard");
  }

  try {
    const res = await apiFetch<AuthedResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    });
    await writeSession(res);
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "login failed" };
  }
  redirect("/dashboard");
}

export async function requestPasswordResetAction(
  _: ActionState,
  form: FormData,
): Promise<ActionState> {
  if (!isSupabaseConfigured()) {
    return { error: "Password recovery is only available on the hosted application." };
  }

  const email = String(form.get("email") ?? "").trim();
  if (!email) return { error: "Enter the email address used for your account." };

  const supabase = await createSupabaseServerClient();
  const appUrl = process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3001";
  const redirectTo = `${appUrl}/auth/confirm?next=${encodeURIComponent("/auth/update-password")}`;
  const { error } = await supabase.auth.resetPasswordForEmail(email, { redirectTo });
  if (error) return { error: error.message };

  return {
    message:
      "If an account exists for that email, a secure password-reset link is on its way. Check your inbox and spam folder.",
  };
}

export async function updatePasswordAction(_: ActionState, form: FormData): Promise<ActionState> {
  if (!isSupabaseConfigured()) {
    return { error: "Password recovery is only available on the hosted application." };
  }

  const password = String(form.get("password") ?? "");
  const confirmation = String(form.get("password_confirmation") ?? "");
  if (password.length < 8) return { error: "Use at least 8 characters." };
  if (password !== confirmation) return { error: "The passwords do not match." };

  const supabase = await createSupabaseServerClient();
  const { data, error } = await supabase.auth.updateUser({ password });
  if (error) return { error: error.message };
  if (!data.user) return { error: "The recovery link has expired. Request a new one." };

  const {
    data: { session },
  } = await supabase.auth.getSession();
  if (!session) return { error: "The recovery link has expired. Request a new one." };

  try {
    await bootstrapSupabaseUser(session.access_token);
  } catch (error) {
    return { error: error instanceof ApiError ? error.message : "Account setup failed" };
  }
  redirect("/dashboard");
}

export async function logoutAction(): Promise<void> {
  if (isSupabaseConfigured()) {
    const supabase = await createSupabaseServerClient();
    await supabase.auth.signOut();
  } else {
    await clearSession();
  }
  redirect("/login");
}

/* ─── Billing ───────────────────────────────────────────────────────────── */

export async function startCheckoutAction(
  plan: "starter" | "growth" | "enterprise",
): Promise<void> {
  const session = await readSession();
  if (!session) redirect("/login");

  let destination: string;
  try {
    const result = await apiFetch<BillingUrlJson>("/billing/checkout", {
      method: "POST",
      token: session.token,
      body: JSON.stringify({ plan }),
    });
    destination = result.url;
  } catch (error) {
    const message = error instanceof ApiError ? error.message : "checkout is unavailable";
    redirect(`/dashboard/billing?error=${encodeURIComponent(message)}`);
  }
  redirect(destination);
}

export async function openBillingPortalAction(): Promise<void> {
  const session = await readSession();
  if (!session) redirect("/login");

  let destination: string;
  try {
    const result = await apiFetch<BillingUrlJson>("/billing/portal", {
      method: "POST",
      token: session.token,
    });
    destination = result.url;
  } catch (error) {
    const message = error instanceof ApiError ? error.message : "billing portal is unavailable";
    redirect(`/dashboard/billing?error=${encodeURIComponent(message)}`);
  }
  redirect(destination);
}

export async function createInviteAction(_: ActionState, form: FormData): Promise<ActionState> {
  const session = await readSession();
  if (!session) return { error: "not authenticated" };

  let invite: InviteJson;
  try {
    invite = await apiFetch<InviteJson>("/invites", {
      method: "POST",
      token: session.token,
      body: JSON.stringify({
        email: String(form.get("email") ?? "").trim(),
        role: String(form.get("role") ?? "manager"),
      }),
    });
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "invite failed" };
  }
  revalidatePath("/dashboard/team");
  return { inviteToken: invite.token };
}

/* ─── Properties ─────────────────────────────────────────────────────────── */

function propertyBody(form: FormData) {
  return {
    name: String(form.get("name") ?? "").trim(),
    type: String(form.get("type") ?? "student"),
    address_line1: String(form.get("address_line1") ?? "").trim() || null,
    city: String(form.get("city") ?? "").trim() || null,
    postcode: String(form.get("postcode") ?? "").trim() || null,
    description: String(form.get("description") ?? "").trim() || null,
  };
}

export async function createPropertyAction(_: ActionState, form: FormData): Promise<ActionState> {
  const session = await readSession();
  if (!session) return { error: "not authenticated" };

  let prop: PropertyJson;
  try {
    prop = await apiFetch<PropertyJson>("/properties", {
      method: "POST",
      token: session.token,
      body: JSON.stringify(propertyBody(form)),
    });
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "create failed" };
  }
  revalidatePath("/dashboard/properties");
  redirect(`/dashboard/properties/${prop.id}`);
}

export async function updatePropertyAction(
  propertyId: string,
  _: ActionState,
  form: FormData,
): Promise<ActionState> {
  const session = await readSession();
  if (!session) return { error: "not authenticated" };

  try {
    await apiFetch<PropertyJson>(`/properties/${propertyId}`, {
      method: "PATCH",
      token: session.token,
      body: JSON.stringify(propertyBody(form)),
    });
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "update failed" };
  }

  revalidatePath(`/dashboard/properties/${propertyId}`);
  revalidatePath(`/dashboard/properties/${propertyId}/settings`);
  revalidatePath("/dashboard/properties");
  return { message: "Property details saved." };
}

export async function uploadPropertyImageAction(
  propertyId: string,
  _: ActionState,
  form: FormData,
): Promise<ActionState> {
  const session = await readSession();
  if (!session) return { error: "not authenticated" };

  const file = form.get("file");
  if (!(file instanceof File) || file.size === 0) return { error: "no file selected" };

  const outbound = new FormData();
  outbound.append("file", file);
  const backend = process.env.BACKEND_URL ?? "http://localhost:8080";
  const res = await fetch(`${backend}/api/v1/properties/${propertyId}/hero-image`, {
    method: "POST",
    headers: { Authorization: `Bearer ${session.token}` },
    body: outbound,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    return { error: (body?.detail as string) ?? `upload failed (${res.status})` };
  }
  revalidatePath(`/dashboard/properties/${propertyId}`);
  revalidatePath(`/dashboard/properties/${propertyId}/settings`);
  return { message: "Property photo uploaded. Guests will see it as property context." };
}

export async function deletePropertyAction(propertyId: string): Promise<void> {
  const session = await readSession();
  if (!session) return;
  await apiFetch<null>(`/properties/${propertyId}`, {
    method: "DELETE",
    token: session.token,
  }).catch(() => null);
  revalidatePath("/dashboard/properties");
  redirect("/dashboard/properties");
}

/* ─── Rooms ──────────────────────────────────────────────────────────────── */

function _parseFacilityIds(form: FormData): string[] {
  return form.getAll("facility_ids").map(String).filter(Boolean);
}

export async function createRoomAction(
  propertyId: string,
  _: ActionState,
  form: FormData,
): Promise<ActionState> {
  const session = await readSession();
  if (!session) return { error: "not authenticated" };

  const body = {
    name: String(form.get("name") ?? "").trim(),
    room_type: String(form.get("room_type") ?? "studio"),
    price_amount: String(form.get("price_amount") ?? ""),
    price_currency: String(form.get("price_currency") ?? "GBP"),
    price_period: String(form.get("price_period") ?? "week"),
    is_available: form.get("is_available") === "on",
    size_sqm: form.get("size_sqm") ? String(form.get("size_sqm")) : null,
    floor: form.get("floor") ? Number(form.get("floor")) : null,
    description: String(form.get("description") ?? "").trim() || null,
    available_from: String(form.get("available_from") ?? "") || null,
    available_until: String(form.get("available_until") ?? "") || null,
    facility_ids: _parseFacilityIds(form),
  };

  let room: RoomJson;
  try {
    room = await apiFetch<RoomJson>(`/properties/${propertyId}/rooms`, {
      method: "POST",
      token: session.token,
      body: JSON.stringify(body),
    });
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "create failed" };
  }
  revalidatePath(`/dashboard/properties/${propertyId}`);
  redirect(`/dashboard/properties/${propertyId}/rooms/${room.id}`);
}

export async function updateRoomAction(
  propertyId: string,
  roomId: string,
  _: ActionState,
  form: FormData,
): Promise<ActionState> {
  const session = await readSession();
  if (!session) return { error: "not authenticated" };

  const body = {
    name: String(form.get("name") ?? "").trim(),
    room_type: String(form.get("room_type") ?? "studio"),
    price_amount: String(form.get("price_amount") ?? ""),
    price_period: String(form.get("price_period") ?? "week"),
    is_available: form.get("is_available") === "on",
    size_sqm: form.get("size_sqm") ? String(form.get("size_sqm")) : null,
    floor: form.get("floor") ? Number(form.get("floor")) : null,
    description: String(form.get("description") ?? "").trim() || null,
    available_from: String(form.get("available_from") ?? "") || null,
    available_until: String(form.get("available_until") ?? "") || null,
    facility_ids: _parseFacilityIds(form),
  };

  try {
    await apiFetch<RoomJson>(`/rooms/${roomId}`, {
      method: "PATCH",
      token: session.token,
      body: JSON.stringify(body),
    });
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "update failed" };
  }
  revalidatePath(`/dashboard/properties/${propertyId}/rooms/${roomId}`);
  revalidatePath(`/dashboard/properties/${propertyId}`);
  return null;
}

export async function deleteRoomAction(propertyId: string, roomId: string): Promise<void> {
  const session = await readSession();
  if (!session) return;
  await apiFetch<null>(`/rooms/${roomId}`, {
    method: "DELETE",
    token: session.token,
  }).catch(() => null);
  revalidatePath(`/dashboard/properties/${propertyId}`);
  redirect(`/dashboard/properties/${propertyId}`);
}

export async function uploadRoomImageAction(
  propertyId: string,
  roomId: string,
  _: ActionState,
  form: FormData,
): Promise<ActionState> {
  const session = await readSession();
  if (!session) return { error: "not authenticated" };

  const file = form.get("file");
  if (!(file instanceof File) || file.size === 0) return { error: "no file selected" };

  const outbound = new FormData();
  outbound.append("file", file);

  const backend = process.env.BACKEND_URL ?? "http://localhost:8080";
  const res = await fetch(`${backend}/api/v1/rooms/${roomId}/images`, {
    method: "POST",
    headers: { Authorization: `Bearer ${session.token}` },
    body: outbound,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    return { error: (body?.detail as string) ?? `upload failed (${res.status})` };
  }
  revalidatePath(`/dashboard/properties/${propertyId}/rooms/${roomId}`);
  revalidatePath(`/dashboard/properties/${propertyId}/capture`);
  revalidatePath(`/dashboard/properties/${propertyId}`);
  return { message: "Photo added to the property capture set." };
}

export async function startReconstructionAction(
  propertyId: string,
  _: ActionState,
  _form: FormData,
): Promise<ActionState> {
  const session = await readSession();
  if (!session) return { error: "not authenticated" };

  try {
    await apiFetch<ReconstructionJobJson>(`/properties/${propertyId}/reconstructions`, {
      method: "POST",
      token: session.token,
    });
  } catch (error) {
    return {
      error: error instanceof ApiError ? error.message : "could not start reconstruction",
    };
  }
  revalidatePath(`/dashboard/properties/${propertyId}/capture`);
  return { message: "Private 3D preview job queued." };
}

/* ─── Documents ──────────────────────────────────────────────────────────── */

export async function uploadDocumentAction(
  propertyId: string,
  _: ActionState,
  form: FormData,
): Promise<ActionState> {
  const session = await readSession();
  if (!session) return { error: "not authenticated" };

  const file = form.get("file");
  if (!(file instanceof File) || file.size === 0) return { error: "no file selected" };

  const outbound = new FormData();
  outbound.append("file", file);

  const backend = process.env.BACKEND_URL ?? "http://localhost:8080";
  const res = await fetch(`${backend}/api/v1/properties/${propertyId}/documents`, {
    method: "POST",
    headers: { Authorization: `Bearer ${session.token}` },
    body: outbound,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    return { error: (body?.detail as string) ?? `upload failed (${res.status})` };
  }
  revalidatePath(`/dashboard/properties/${propertyId}/documents`);
  return null;
}

export async function deleteDocumentAction(propertyId: string, documentId: string): Promise<void> {
  const session = await readSession();
  if (!session) return;
  await apiFetch<null>(`/documents/${documentId}`, {
    method: "DELETE",
    token: session.token,
  }).catch(() => null);
  revalidatePath(`/dashboard/properties/${propertyId}/documents`);
}

/* ─── Viewings ───────────────────────────────────────────────────────────── */

export async function updateViewingStatusAction(
  viewingId: string,
  newStatus: "confirmed" | "declined" | "cancelled" | "completed" | "no_show",
): Promise<void> {
  const session = await readSession();
  if (!session) return;
  await apiFetch(`/viewings/${viewingId}`, {
    method: "PATCH",
    token: session.token,
    body: JSON.stringify({ status: newStatus }),
  }).catch(() => null);
  revalidatePath("/dashboard/viewings");
  revalidatePath("/dashboard/analytics");
}

export async function updateConversationStatusAction(
  conversationId: string,
  newStatus: "active" | "resolved",
): Promise<void> {
  const session = await readSession();
  if (!session) return;
  await apiFetch(`/conversations/${conversationId}`, {
    method: "PATCH",
    token: session.token,
    body: JSON.stringify({ status: newStatus }),
  }).catch(() => null);
  revalidatePath("/dashboard/conversations");
  revalidatePath(`/dashboard/conversations/${conversationId}`);
  revalidatePath("/dashboard/analytics");
}

/* ─── Scoring config ─────────────────────────────────────────────────────── */

export async function updateScoringConfigAction(
  _: ActionState,
  form: FormData,
): Promise<ActionState> {
  const session = await readSession();
  if (!session) return { error: "not authenticated" };

  const keys = ["budget", "room_type", "facilities", "location", "availability", "lifestyle"];
  const weights: Record<string, number> = {};
  for (const k of keys) {
    const v = Number(form.get(k) ?? 0);
    if (!Number.isFinite(v) || v < 0) return { error: `bad weight for ${k}` };
    weights[k] = v;
  }

  try {
    await apiFetch("/scoring-config", {
      method: "PUT",
      token: session.token,
      body: JSON.stringify({ weights }),
    });
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "save failed" };
  }
  revalidatePath("/dashboard/settings/scoring");
  return null;
}

/* ─── RAG search ─────────────────────────────────────────────────────────── */

export async function ragSearchAction(
  propertyId: string | null,
  _: ActionState,
  form: FormData,
): Promise<ActionState> {
  const session = await readSession();
  if (!session) return { error: "not authenticated" };

  const q = String(form.get("q") ?? "").trim();
  if (!q) return { error: "query is empty" };

  const params = new URLSearchParams({ q, limit: "5" });
  if (propertyId) params.set("property_id", propertyId);

  try {
    const chunks = await apiFetch<ChunkJson[]>(`/rag/search?${params}`, {
      token: session.token,
    });
    return { chunks };
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "search failed" };
  }
}

/* ─── Invites (existing) ─────────────────────────────────────────────────── */

export async function acceptInviteAction(
  token: string,
  _: ActionState,
  form: FormData,
): Promise<ActionState> {
  const fullName = String(form.get("full_name") ?? "").trim() || null;
  const password = String(form.get("password") ?? "");

  if (isSupabaseConfigured()) {
    let invite: InviteJson;
    try {
      invite = await apiFetch<InviteJson>(`/invites/lookup/${token}`);
    } catch (e) {
      return { error: e instanceof ApiError ? e.message : "invite lookup failed" };
    }

    const supabase = await createSupabaseServerClient();
    const appUrl = process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3001";
    const { data, error } = await supabase.auth.signUp({
      email: invite.email,
      password,
      options: {
        data: { full_name: fullName, invite_token: token },
        emailRedirectTo: `${appUrl}/auth/confirm`,
      },
    });
    if (error) return { error: error.message };
    if (!data.session) {
      return {
        message: "Check your email to confirm your account and finish joining the workspace.",
      };
    }
    try {
      await acceptSupabaseInvite(data.session.access_token, token, fullName);
    } catch (e) {
      return { error: e instanceof ApiError ? e.message : "accept failed" };
    }
    redirect("/dashboard");
  }

  const body = {
    token,
    password,
    full_name: fullName,
  };
  try {
    const res = await apiFetch<AuthedResponse>("/invites/accept", {
      method: "POST",
      body: JSON.stringify(body),
    });
    await writeSession(res);
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "accept failed" };
  }
  redirect("/dashboard");
}
