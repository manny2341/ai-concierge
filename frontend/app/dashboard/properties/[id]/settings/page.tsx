import Link from "next/link";
import { PropertyTabs } from "@/components/dashboard/PropertyTabs";
import { updatePropertyAction } from "@/lib/actions";
import { apiFetch, type DocumentJson, type PropertyJson, type RoomJson } from "@/lib/api";
import { requireSession } from "@/lib/session";
import { PropertyForm } from "../../new/property-form";
import { PropertyImageUpload } from "./property-image-upload";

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

      <div className="max-w-2xl space-y-6">
        <PropertyForm action={action} initial={property} submitLabel="Save changes" />

        <section className="rounded-lg border border-border bg-background p-6">
          <h2 className="font-semibold">Guest-facing property image</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            This provides visual context in the guest room gallery. Exact room photos are uploaded
            from each room page.
          </p>
          {property.hero_image_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={property.hero_image_url}
              alt={`${property.name} property overview`}
              className="my-4 aspect-[16/9] w-full rounded-lg border border-border object-cover"
            />
          ) : (
            <div className="my-4 flex aspect-[16/9] items-center justify-center rounded-lg border border-dashed border-border bg-secondary/20 text-sm text-muted-foreground">
              No property photo uploaded yet
            </div>
          )}
          <PropertyImageUpload propertyId={property.id} />
        </section>
      </div>
    </div>
  );
}
