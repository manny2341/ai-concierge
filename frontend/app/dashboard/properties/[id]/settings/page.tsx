import Link from "next/link";
import { PropertyTabs } from "@/components/dashboard/PropertyTabs";
import { updatePropertyAction } from "@/lib/actions";
import { apiFetch, type DocumentJson, type PropertyJson, type RoomJson } from "@/lib/api";
import { requireSession } from "@/lib/session";
import { PropertyForm } from "../../new/property-form";

export default async function PropertySettingsPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const session = await requireSession();
  const [property, rooms, documents] = await Promise.all([
    apiFetch<PropertyJson>(`/properties/${id}`, { token: session.token }),
    apiFetch<RoomJson[]>(`/properties/${id}/rooms`, { token: session.token }),
    apiFetch<DocumentJson[]>(`/properties/${id}/documents`, { token: session.token }),
  ]);
  const action = updatePropertyAction.bind(null, property.id);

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

      <header>
        <h1 className="text-2xl font-semibold tracking-tight">{property.name}</h1>
        <p className="text-sm text-muted-foreground">
          Keep the property details shown to guests accurate and up to date.
        </p>
      </header>

      <PropertyTabs
        propertyId={property.id}
        active="settings"
        counts={{ rooms: rooms.length, documents: documents.length }}
      />

      <div className="max-w-2xl">
        <PropertyForm action={action} initial={property} submitLabel="Save changes" />
      </div>
    </div>
  );
}
