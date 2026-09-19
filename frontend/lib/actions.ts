"use server";

import { redirect } from "next/navigation";
import { revalidatePath } from "next/cache";
import {
  apiFetch,
  ApiError,
  type AuthedResponse,
  type ChunkJson,
  type InviteJson,
  type PropertyJson,
  type RoomJson,
} from "@/lib/api";
import { clearSession, readSession, writeSession } from "@/lib/session";

export type ActionState = {
  error?: string;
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

export async function logoutAction(): Promise<void> {
  await clearSession();
  redirect("/login");
}

export async function createInviteAction(
  _: ActionState,
  form: FormData,
): Promise<ActionState> {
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

export async function createPropertyAction(
  _: ActionState,
  form: FormData,
): Promise<ActionState> {
  const session = await readSession();
  if (!session) return { error: "not authenticated" };

  const body = {
    name: String(form.get("name") ?? "").trim(),
    type: String(form.get("type") ?? "student"),
    city: String(form.get("city") ?? "").trim() || null,
    postcode: String(form.get("postcode") ?? "").trim() || null,
    description: String(form.get("description") ?? "").trim() || null,
  };

  let prop: PropertyJson;
  try {
    prop = await apiFetch<PropertyJson>("/properties", {
      method: "POST",
      token: session.token,
      body: JSON.stringify(body),
    });
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "create failed" };
  }
  revalidatePath("/dashboard/properties");
  redirect(`/dashboard/properties/${prop.id}`);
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
  return null;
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

export async function deleteDocumentAction(
  propertyId: string,
  documentId: string,
): Promise<void> {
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
  const body = {
    token,
    password: String(form.get("password") ?? ""),
    full_name: String(form.get("full_name") ?? "").trim() || null,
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
