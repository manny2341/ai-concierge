import Link from "next/link";
import { apiFetch, type DocumentJson, type PropertyJson, type RoomJson } from "@/lib/api";
import { requireSession } from "@/lib/session";
import { PropertyTabs } from "@/components/dashboard/PropertyTabs";
import { DeletePropertyButton } from "./delete-button";

export default async function PropertyDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const session = await requireSession();
  const [prop, rooms, docs] = await Promise.all([
    apiFetch<PropertyJson>(`/properties/${id}`, { token: session.token }),
    apiFetch<RoomJson[]>(`/properties/${id}/rooms`, { token: session.token }),
    apiFetch<DocumentJson[]>(`/properties/${id}/documents`, { token: session.token }),
  ]);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <Link
          href="/dashboard/properties"
          className="text-sm text-muted-foreground hover:underline"
        >
          ← All properties
        </Link>
      </div>

      <header className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{prop.name}</h1>
          <p className="text-sm text-muted-foreground">
            <span className="uppercase">{prop.type.replace("_", " ")}</span>
            {prop.city ? <> · {prop.city}</> : null}
            {prop.postcode ? <> · {prop.postcode}</> : null}
          </p>
          {prop.description && (
            <p className="mt-3 max-w-2xl text-sm">{prop.description}</p>
          )}
        </div>
        <DeletePropertyButton propertyId={prop.id} />
      </header>

      <PropertyTabs
        propertyId={prop.id}
        active="rooms"
        counts={{ rooms: rooms.length, documents: docs.length }}
      />

      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Rooms</h2>
        <Link
          href={`/dashboard/properties/${prop.id}/rooms/new`}
          className="inline-flex h-9 items-center rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground hover:opacity-90"
        >
          + Add room
        </Link>
      </div>

      {rooms.length === 0 ? (
        <div className="rounded-lg border border-dashed border-border p-6 text-center text-sm text-muted-foreground">
          No rooms yet. Add one to make this property visible to the AI concierge.
        </div>
      ) : (
        <div className="overflow-hidden rounded-lg border border-border bg-background">
          <table className="w-full text-sm">
            <thead className="bg-secondary/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
              <tr>
                <th className="px-4 py-2">Name</th>
                <th className="px-4 py-2">Type</th>
                <th className="px-4 py-2">Price</th>
                <th className="px-4 py-2">Facilities</th>
                <th className="px-4 py-2">Images</th>
                <th className="px-4 py-2">Available</th>
              </tr>
            </thead>
            <tbody>
              {rooms.map((r) => (
                <tr key={r.id} className="border-t border-border">
                  <td className="px-4 py-3">
                    <Link
                      href={`/dashboard/properties/${prop.id}/rooms/${r.id}`}
                      className="font-medium hover:underline"
                    >
                      {r.name}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-muted-foreground">
                    {r.room_type.replace("_", " ")}
                  </td>
                  <td className="px-4 py-3">
                    £{r.price_amount}/{r.price_period}
                  </td>
                  <td className="px-4 py-3 text-muted-foreground">
                    {r.facility_ids.length}
                  </td>
                  <td className="px-4 py-3 text-muted-foreground">{r.images.length}</td>
                  <td className="px-4 py-3">
                    {r.is_available ? (
                      <span className="text-green-600">Yes</span>
                    ) : (
                      <span className="text-muted-foreground">No</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
