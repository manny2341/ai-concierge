import Link from "next/link";
import {
  apiFetch,
  type DocumentJson,
  type PropertyJson,
  type RoomJson,
} from "@/lib/api";
import { requireSession } from "@/lib/session";
import { PropertyTabs } from "@/components/dashboard/PropertyTabs";
import { DocumentsPanel } from "./documents-panel";
import { SearchPanel } from "./search-panel";

export const dynamic = "force-dynamic";

export default async function PropertyDocumentsPage({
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

      <header>
        <h1 className="text-2xl font-semibold tracking-tight">{prop.name}</h1>
        <p className="text-sm text-muted-foreground">
          Knowledge base powering the AI concierge for this property.
        </p>
      </header>

      <PropertyTabs
        propertyId={prop.id}
        active="documents"
        counts={{ rooms: rooms.length, documents: docs.length }}
      />

      <DocumentsPanel propertyId={prop.id} documents={docs} />

      <section className="rounded-lg border border-border bg-background p-6">
        <h2 className="mb-2 font-semibold">Test the knowledge base</h2>
        <p className="mb-4 text-sm text-muted-foreground">
          Ask a question — the concierge will pull the most relevant chunks from the
          documents above. Documents must reach{" "}
          <span className="rounded bg-muted px-1 py-0.5 text-xs">ready</span> status first.
        </p>
        <SearchPanel propertyId={prop.id} />
      </section>
    </div>
  );
}
