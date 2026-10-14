import { readSession } from "@/lib/session";

export const dynamic = "force-dynamic";

export async function GET(): Promise<Response> {
  const session = await readSession();
  if (!session) return new Response("Not authenticated", { status: 401 });

  const backend = process.env.BACKEND_URL ?? "http://localhost:8080";
  const response = await fetch(`${backend}/api/v1/analytics/pilot-report.csv`, {
    headers: { Authorization: `Bearer ${session.token}` },
    cache: "no-store",
  });
  if (!response.ok) return new Response("Pilot report unavailable", { status: response.status });

  return new Response(await response.arrayBuffer(), {
    headers: {
      "Content-Type": response.headers.get("Content-Type") ?? "text/csv; charset=utf-8",
      "Content-Disposition":
        response.headers.get("Content-Disposition") ??
        'attachment; filename="ai-concierge-pilot.csv"',
      "Cache-Control": "private, no-store",
    },
  });
}
