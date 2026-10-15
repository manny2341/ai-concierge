"use client";

import Link from "next/link";
import { useState } from "react";
import type { PublicRoomJson } from "@/lib/api";
import { RoomVisual } from "./RoomVisual";

const CURRENCY_SYMBOL: Record<string, string> = { GBP: "£", USD: "$", EUR: "€" };

export function RoomCatalog({ slug, rooms }: { slug: string; rooms: PublicRoomJson[] }) {
  const [property, setProperty] = useState("all");
  const [roomType, setRoomType] = useState("all");
  const properties = Array.from(new Set(rooms.map((room) => room.property_name)));
  const roomTypes = Array.from(new Set(rooms.map((room) => room.room_type)));
  const visibleRooms = rooms.filter(
    (room) =>
      (property === "all" || room.property_name === property) &&
      (roomType === "all" || room.room_type === roomType),
  );

  return (
    <>
      <div className="motion-enter motion-enter-delay-2 mb-6 flex flex-wrap items-end gap-3 rounded-2xl border border-black/10 bg-white/65 p-4">
        <Filter label="Property" value={property} onChange={setProperty}>
          <option value="all">All properties</option>
          {properties.map((name) => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </Filter>
        <Filter label="Room type" value={roomType} onChange={setRoomType}>
          <option value="all">All room types</option>
          {roomTypes.map((type) => (
            <option key={type} value={type}>
              {type.replaceAll("_", " ")}
            </option>
          ))}
        </Filter>
        <div className="ml-auto pb-2 text-xs text-muted-foreground">
          {visibleRooms.length} {visibleRooms.length === 1 ? "room" : "rooms"}
        </div>
      </div>

      {visibleRooms.length > 0 ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {visibleRooms.map((room) => {
            const symbol = CURRENCY_SYMBOL[room.price_currency] ?? `${room.price_currency} `;
            const cardImage = room.images[0] ?? room.property_hero_image_url;
            const usesPropertyImage =
              room.images.length === 0 && Boolean(room.property_hero_image_url);
            return (
              <Link
                key={room.id}
                href={`/c/${slug}/rooms/${room.id}`}
                className="motion-card motion-reveal group overflow-hidden rounded-2xl border border-black/10 bg-[#f8f5ed] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-black"
              >
                <div className="relative">
                  <RoomVisual
                    image={cardImage}
                    name={usesPropertyImage ? `${room.property_name} property overview` : room.name}
                    roomType={room.room_type}
                  />
                  {usesPropertyImage ? (
                    <span className="absolute left-3 top-3 rounded-full bg-black/75 px-2.5 py-1 text-[9px] uppercase tracking-[0.14em] text-white">
                      Property overview
                    </span>
                  ) : room.images.length > 0 ? (
                    <span className="absolute left-3 top-3 rounded-full bg-black/75 px-2.5 py-1 text-[9px] uppercase tracking-[0.14em] text-white">
                      Exact room photo
                    </span>
                  ) : null}
                </div>
                <div className="p-5">
                  <div className="text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
                    {room.property_name}
                    {room.property_city ? ` · ${room.property_city}` : ""}
                  </div>
                  <h2 className="mt-2 text-xl font-semibold tracking-tight">{room.name}</h2>
                  <div className="mt-3 flex items-end justify-between gap-3">
                    <div>
                      <span className="text-lg font-semibold">
                        {symbol}
                        {room.price_amount}
                      </span>
                      <span className="text-xs text-muted-foreground"> / {room.price_period}</span>
                    </div>
                    <span className="text-xs font-medium underline underline-offset-4 group-hover:no-underline">
                      View room
                    </span>
                  </div>
                  <div className="mt-4 flex flex-wrap gap-1.5">
                    {room.facility_labels.slice(0, 3).map((facility) => (
                      <span
                        key={facility}
                        className="rounded-full bg-black/5 px-2 py-1 text-[10px]"
                      >
                        {facility}
                      </span>
                    ))}
                  </div>
                </div>
              </Link>
            );
          })}
        </div>
      ) : (
        <div className="rounded-2xl border border-dashed border-black/20 p-12 text-center">
          <h2 className="font-semibold">No rooms match those filters</h2>
          <button
            type="button"
            onClick={() => {
              setProperty("all");
              setRoomType("all");
            }}
            className="mt-3 text-sm underline underline-offset-4"
          >
            Clear filters
          </button>
        </div>
      )}
    </>
  );
}

function Filter({
  label,
  value,
  onChange,
  children,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  children: React.ReactNode;
}) {
  return (
    <label className="block min-w-48 flex-1 sm:flex-none">
      <span className="mb-1.5 block text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
        {label}
      </span>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-10 w-full rounded-lg border border-black/15 bg-white px-3 text-sm capitalize sm:w-56"
      >
        {children}
      </select>
    </label>
  );
}
