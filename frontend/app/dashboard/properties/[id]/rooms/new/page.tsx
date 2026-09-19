import Link from "next/link";
import { apiFetch, type FacilityJson, type PropertyJson } from "@/lib/api";
import { createRoomAction } from "@/lib/actions";
import { requireSession } from "@/lib/session";
import { RoomForm } from "@/components/forms/RoomForm";

export default async function NewRoomPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const session = await requireSession();
  const [prop, facilities] = await Promise.all([
    apiFetch<PropertyJson>(`/properties/${id}`, { token: session.token }),
    apiFetch<FacilityJson[]>("/facilities", { token: session.token }),
  ]);

  const action = createRoomAction.bind(null, id);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <Link
          href={`/dashboard/properties/${id}`}
          className="text-sm text-muted-foreground hover:underline"
        >
          ← {prop.name}
        </Link>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight">Add room</h1>
      </div>
      <RoomForm action={action} facilities={facilities} submitLabel="Create room" />
    </div>
  );
}
