import Link from "next/link";
import { apiFetch, type FacilityJson, type PropertyJson, type RoomJson } from "@/lib/api";
import { updateRoomAction } from "@/lib/actions";
import { requireSession } from "@/lib/session";
import { RoomForm } from "@/components/forms/RoomForm";
import { ImageUpload } from "./image-upload";
import { DeleteRoomButton } from "./delete-button";

export default async function EditRoomPage({
  params,
}: {
  params: Promise<{ id: string; roomId: string }>;
}) {
  const { id, roomId } = await params;
  const session = await requireSession();
  const [prop, room, facilities] = await Promise.all([
    apiFetch<PropertyJson>(`/properties/${id}`, { token: session.token }),
    apiFetch<RoomJson>(`/rooms/${roomId}`, { token: session.token }),
    apiFetch<FacilityJson[]>("/facilities", { token: session.token }),
  ]);

  const action = updateRoomAction.bind(null, id, roomId);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <Link
            href={`/dashboard/properties/${id}`}
            className="text-sm text-muted-foreground hover:underline"
          >
            ← {prop.name}
          </Link>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight">Edit {room.name}</h1>
        </div>
        <DeleteRoomButton propertyId={id} roomId={roomId} />
      </div>

      <RoomForm
        action={action}
        facilities={facilities}
        initial={room}
        submitLabel="Save changes"
      />

      <section className="rounded-lg border border-border bg-background p-6">
        <h2 className="mb-3 font-semibold">Images ({room.images.length})</h2>
        {room.images.length > 0 ? (
          <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
            {room.images.map((url) => (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                key={url}
                src={url}
                alt=""
                className="aspect-square w-full rounded-md border border-border object-cover"
              />
            ))}
          </div>
        ) : (
          <p className="mb-4 text-sm text-muted-foreground">No images yet.</p>
        )}
        <ImageUpload propertyId={id} roomId={roomId} />
      </section>
    </div>
  );
}
