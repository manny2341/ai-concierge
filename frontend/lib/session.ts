"use server";

import { cookies } from "next/headers";
import { apiFetch, type AuthedResponse, type UserJson } from "@/lib/api";
import { isSupabaseConfigured } from "@/lib/supabase/config";
import { createSupabaseServerClient } from "@/lib/supabase/server";

const COOKIE_NAME = "ai-concierge-session";
const COOKIE_MAX_AGE = 60 * 60 * 24; // 24h — matches DEV_JWT_TTL_MINUTES default

type SessionCookie = {
  token: string;
  user: UserJson;
  expires_at: string;
};

export async function readSession(): Promise<SessionCookie | null> {
  if (isSupabaseConfigured()) {
    const supabase = await createSupabaseServerClient();
    const {
      data: { user },
      error: userError,
    } = await supabase.auth.getUser();
    if (userError || !user) return null;

    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return null;

    try {
      const backendUser = await apiFetch<UserJson>("/auth/me", {
        token: session.access_token,
      });
      return {
        token: session.access_token,
        user: backendUser,
        expires_at: new Date(
          (session.expires_at ?? Math.floor(Date.now() / 1000) + 3600) * 1000,
        ).toISOString(),
      };
    } catch {
      return null;
    }
  }

  const raw = (await cookies()).get(COOKIE_NAME)?.value;
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as SessionCookie;
    if (new Date(parsed.expires_at) < new Date()) return null;
    return parsed;
  } catch {
    return null;
  }
}

export async function writeSession(payload: AuthedResponse): Promise<void> {
  const jar = await cookies();
  jar.set(COOKIE_NAME, JSON.stringify({
    token: payload.token.access_token,
    user: payload.user,
    expires_at: payload.token.expires_at,
  }), {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    maxAge: COOKIE_MAX_AGE,
    path: "/",
  });
}

export async function clearSession(): Promise<void> {
  (await cookies()).delete(COOKIE_NAME);
}

export async function requireSession(): Promise<SessionCookie> {
  const s = await readSession();
  if (!s) throw new Error("Not authenticated");
  return s;
}
