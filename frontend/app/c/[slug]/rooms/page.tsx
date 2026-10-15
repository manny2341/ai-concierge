import Link from "next/link";
import { notFound } from "next/navigation";
import { GuestNav } from "@/components/chat/GuestNav";
import { RoomCatalog } from "@/components/chat/RoomCatalog";
import { apiFetch, type PublicRoomCatalogJson } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function PublicRoomsPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  let catalog: PublicRoomCatalogJson;
  try {
    catalog = await apiFetch<PublicRoomCatalogJson>(`/chat/catalog/${encodeURIComponent(slug)}`);
  } catch {
    notFound();
  }

  return (
    <main className="min-h-screen bg-[#eee8d9] text-[#151515]">
      <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 md:py-10 lg:px-10">
        <GuestNav slug={slug} tenantName={catalog.tenant_name} active="rooms" />

        <section className="motion-enter motion-enter-delay-1 mb-8 grid gap-5 border-b border-black/10 pb-8 md:grid-cols-[1fr_auto] md:items-end">
          <div>
            <p className="text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
              Available now
            </p>
            <h1 className="mt-2 max-w-3xl text-4xl font-semibold tracking-[-0.04em] sm:text-5xl">
              Find a room that feels right.
            </h1>
            <p className="mt-4 max-w-2xl text-sm leading-6 text-black/60">
              Compare prices, facilities and availability. Open any room for full details or ask the
              concierge to help narrow the choice.
            </p>
          </div>
          <Link
            href={`/c/${slug}`}
            className="inline-flex min-h-11 items-center justify-center rounded-full border border-black/20 px-5 text-sm font-medium hover:bg-black hover:text-white"
          >
            Help me choose
          </Link>
        </section>

        <RoomCatalog slug={slug} rooms={catalog.rooms} />
      </div>
    </main>
  );
}
