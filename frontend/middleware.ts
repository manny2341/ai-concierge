import { NextResponse, type NextRequest } from "next/server";

const SESSION_COOKIE = "ai-concierge-session";

export function middleware(req: NextRequest) {
  const isDashboard = req.nextUrl.pathname.startsWith("/dashboard");
  if (!isDashboard) return NextResponse.next();

  const raw = req.cookies.get(SESSION_COOKIE)?.value;
  if (!raw) {
    const url = req.nextUrl.clone();
    url.pathname = "/login";
    url.searchParams.set("next", req.nextUrl.pathname);
    return NextResponse.redirect(url);
  }
  try {
    const parsed = JSON.parse(raw) as { expires_at?: string };
    if (parsed.expires_at && new Date(parsed.expires_at) < new Date()) {
      const url = req.nextUrl.clone();
      url.pathname = "/login";
      return NextResponse.redirect(url);
    }
  } catch {
    const url = req.nextUrl.clone();
    url.pathname = "/login";
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/dashboard/:path*"],
};
