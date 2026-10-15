import Link from "next/link";
import { notFound } from "next/navigation";
import { GuestNav } from "@/components/chat/GuestNav";
import { RoomActions } from "@/components/chat/RoomActions";
import { RoomGallery } from "@/components/chat/RoomGallery";
import { apiFetch, type PublicRoomCatalogJson } from "@/lib/api";

export const dynamic = "force-dynamic";

const CURRENCY_SYMBOL: Record<string, string> = { GBP: "£", USD: "$", EUR: "€" };

export default async function PublicRoomDetailPage({
  params,
}: {
  params: Promise<{ slug: string; roomId: string }>;
}) {
  const { slug, roomId } = await params;
  let catalog: PublicRoomCatalogJson;
  try {
    catalog = await apiFetch<PublicRoomCatalogJson>(`/chat/catalog/${encodeURIComponent(slug)}`);
  } catch {
    notFound();
  }
  const room = catalog.rooms.find((candidate) => candidate.id === roomId);
  if (!room) notFound();

  const symbol = CURRENCY_SYMBOL[room.price_currency] ?? `${room.price_currency} `;
  const location = [room.property_city, room.property_postcode].filter(Boolean).join(" · ");

  return (
    <main className="min-h-screen bg-[#eee8d9] text-[#151515]">
      <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 md:py-10 lg:px-10">
        <GuestNav slug={slug} tenantName={catalog.tenant_name} active="rooms" />

        <Link
          href={`/c/${slug}/rooms`}
          className="motion-enter motion-enter-delay-1 mb-5 inline-flex text-xs font-medium underline underline-offset-4"
        >
          ← Back to all rooms
        </Link>

        <div className="motion-enter motion-enter-delay-2 overflow-hidden rounded-3xl border border-black/10 bg-[#f8f5ed]">
          <div className="grid lg:grid-cols-[minmax(0,1.45fr)_minmax(340px,0.75fr)]">
            <RoomGallery
              roomImages={room.images}
              propertyImage={room.property_hero_image_url}
              propertyName={room.property_name}
              name={room.name}
              roomType={room.room_type}
            />

            <section className="flex flex-col p-6 sm:p-8 lg:p-10">
              <div className="text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
                {room.property_name}
                {location ? ` · ${location}` : ""}
              </div>
              <h1 className="mt-3 text-4xl font-semibold tracking-[-0.04em]">{room.name}</h1>
              <p className="mt-2 text-sm capitalize text-black/55">
                {room.room_type.replaceAll("_", " ")}
              </p>

              <div className="mt-7 border-y border-black/10 py-5">
                <span className="text-3xl font-semibold">
                  {symbol}
                  {room.price_amount}
                </span>
                <span className="text-sm text-muted-foreground"> / {room.price_period}</span>
              </div>

              <dl className="grid grid-cols-2 gap-x-5 gap-y-4 border-b border-black/10 py-6 text-sm">
                <RoomFact
                  label="Room size"
                  value={room.size_sqm ? `${room.size_sqm} m²` : "Ask us"}
                />
                <RoomFact label="Floor" value={room.floor != null ? `${room.floor}` : "Ask us"} />
                <RoomFact label="Available from" value={formatDate(room.available_from)} />
                <RoomFact label="Available until" value={formatDate(room.available_until)} />
              </dl>

              <div className="py-6">
                <h2 className="text-xs font-semibold uppercase tracking-[0.14em]">
                  About this room
                </h2>
                <p className="mt-3 text-sm leading-6 text-black/65">
                  {room.description ??
                    `A ${room.room_type.replaceAll("_", " ")} at ${room.property_name}. Ask the concierge for any detail you need.`}
                </p>
              </div>

              <RoomMood roomType={room.room_type} facilities={room.facility_labels} />

              {room.facility_labels.length > 0 ? (
                <div className="mb-8">
                  <h2 className="mb-3 text-xs font-semibold uppercase tracking-[0.14em]">
                    What&apos;s included
                  </h2>
                  <ul className="grid grid-cols-2 gap-2 text-sm">
                    {room.facility_labels.map((facility) => (
                      <li key={facility} className="flex items-center gap-2">
                        <span aria-hidden>✓</span>
                        {facility}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}

              <div className="mt-auto">
                <RoomActions
                  slug={slug}
                  room={{
                    room_id: room.id,
                    room_name: room.name,
                    property_name: room.property_name,
                  }}
                />
              </div>
            </section>
          </div>
        </div>

        {room.property_description ? (
          <section className="motion-reveal mx-auto max-w-3xl py-12 text-center">
            <p className="text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
              About {room.property_name}
            </p>
            <p className="mt-4 text-lg leading-8 text-black/70">{room.property_description}</p>
          </section>
        ) : null}
      </div>
    </main>
  );
}

function RoomFact({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-1 font-medium">{value}</dd>
    </div>
  );
}

function RoomMood({ roomType, facilities }: { roomType: string; facilities: string[] }) {
  const searchable = `${roomType} ${facilities.join(" ")}`.toLowerCase();
  const moods = [
    searchable.includes("quiet") || searchable.includes("silent") ? "Calm & focused" : null,
    searchable.includes("private") || searchable.includes("studio") ? "Private living" : null,
    searchable.includes("shared") || searchable.includes("communal") ? "Social spaces" : null,
    searchable.includes("balcony") ? "Fresh-air connection" : null,
    searchable.includes("step-free") || searchable.includes("accessible") ? "Easy access" : null,
  ].filter((mood): mood is string => mood !== null);

  if (moods.length === 0) return null;
  return (
    <section className="mb-8 rounded-2xl border border-black/10 bg-[#eee8d9] p-4">
      <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-black/45">
        Room atmosphere
      </p>
      <p className="mt-2 text-sm leading-6 text-black/65">
        A quick feel for the space, based on the room type and listed facilities.
      </p>
      <ul className="mt-3 flex flex-wrap gap-2" aria-label="Room atmosphere">
        {moods.slice(0, 3).map((mood) => (
          <li key={mood} className="rounded-full bg-white/75 px-3 py-1.5 text-xs font-medium">
            {mood}
          </li>
        ))}
      </ul>
    </section>
  );
}

function formatDate(value: string | null): string {
  if (!value) return "Ask us";
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(`${value}T00:00:00`));
}
