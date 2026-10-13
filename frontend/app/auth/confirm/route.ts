import { type EmailOtpType } from "@supabase/supabase-js";
import { NextRequest, NextResponse } from "next/server";
import {
  acceptSupabaseInvite,
  bootstrapSupabaseUser,
} from "@/lib/supabase/bootstrap";
import { createSupabaseServerClient } from "@/lib/supabase/server";

function loginError(req: NextRequest, message: string) {
  const url = new URL("/login", req.url);
  url.searchParams.set("error", message);
  return NextResponse.redirect(url);
}

export async function GET(req: NextRequest) {
  const tokenHash = req.nextUrl.searchParams.get("token_hash");
  const type = req.nextUrl.searchParams.get("type") as EmailOtpType | null;
  if (!tokenHash || !type) return loginError(req, "Invalid confirmation link");

  const supabase = await createSupabaseServerClient();
  const { data, error } = await supabase.auth.verifyOtp({
    token_hash: tokenHash,
    type,
  });
  if (error || !data.session) {
    return loginError(req, error?.message ?? "Confirmation failed");
  }

  try {
    const inviteToken =
      req.nextUrl.searchParams.get("invite_token") ??
      (data.user?.user_metadata?.invite_token as string | undefined);
    if (inviteToken) {
      await acceptSupabaseInvite(
        data.session.access_token,
        inviteToken,
        data.user?.user_metadata?.full_name as string | undefined,
      );
    } else {
      await bootstrapSupabaseUser(data.session.access_token, {
        full_name: data.user?.user_metadata?.full_name as string | undefined,
        workspace_name: data.user?.user_metadata?.workspace_name as string | undefined,
      });
    }
  } catch (bootstrapError) {
    const message =
      bootstrapError instanceof Error ? bootstrapError.message : "Account setup failed";
    return loginError(req, message);
  }

  return NextResponse.redirect(new URL("/dashboard", req.url));
}
