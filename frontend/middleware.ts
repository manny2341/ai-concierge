import { createServerClient, type SetAllCookies } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { getSupabaseConfig, isSupabaseConfigured } from "@/lib/supabase/config";

const SESSION_COOKIE = "ai-concierge-session";

function redirectToLogin(req: NextRequest, response?: NextResponse) {
  const url = req.nextUrl.clone();
  url.pathname = "/login";
  url.searchParams.set("next", req.nextUrl.pathname);
  const redirect = NextResponse.redirect(url);
  for (const cookie of response?.cookies.getAll() ?? []) redirect.cookies.set(cookie);
  return redirect;
}

async function supabaseMiddleware(req: NextRequest) {
  const { url, key } = getSupabaseConfig();
  let response = NextResponse.next({ request: req });
  const setAll: SetAllCookies = (cookiesToSet) => {
    for (const { name, value } of cookiesToSet) req.cookies.set(name, value);
    response = NextResponse.next({ request: req });
    for (const { name, value, options } of cookiesToSet) {
      response.cookies.set(name, value, options);
    }
  };
  const supabase = createServerClient(url, key, {
    cookies: {
      getAll: () => req.cookies.getAll(),
      setAll,
    },
  });

  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) return redirectToLogin(req, response);
  return response;
}

export async function middleware(req: NextRequest) {
  const isDashboard = req.nextUrl.pathname.startsWith("/dashboard");
  if (!isDashboard) return NextResponse.next();

  if (isSupabaseConfigured()) return supabaseMiddleware(req);

  const raw = req.cookies.get(SESSION_COOKIE)?.value;
  if (!raw) {
    return redirectToLogin(req);
  }
  try {
    const parsed = JSON.parse(raw) as { expires_at?: string };
    if (parsed.expires_at && new Date(parsed.expires_at) < new Date()) {
      return redirectToLogin(req);
    }
  } catch {
    return redirectToLogin(req);
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/dashboard/:path*"],
};
