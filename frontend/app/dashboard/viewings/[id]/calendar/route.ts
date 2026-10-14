import { readSession } from "@/lib/session";

export const dynamic = "force-dynamic";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
): Promise<Response> {
  const session = await readSession();
  if (!session) return new Response("Not authenticated", { status: 401 });

  const { id } = await params;
  const backend = process.env.BACKEND_URL ?? "http://localhost:8080";
  const response = await fetch(`${backend}/api/v1/viewings/${id}/calendar.ics`, {
    headers: { Authorization: `Bearer ${session.token}` },
    cache: "no-store",
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: string } | null;
    return new Response(body?.detail ?? "Calendar event unavailable", {
      status: response.status,
    });
  }

  return new Response(await response.arrayBuffer(), {
    headers: {
      "Content-Type": response.headers.get("Content-Type") ?? "text/calendar; charset=utf-8",
      "Content-Disposition":
        response.headers.get("Content-Disposition") ?? `attachment; filename="viewing-${id}.ics"`,
      "Cache-Control": "private, no-store",
    },
  });
}
