"use client";

import { useEffect, useState } from "react";
import { RoomVisual } from "./RoomVisual";

type GalleryItem = {
  src: string;
  label: "Exact room photo" | "Property overview";
  alt: string;
};

export function RoomGallery({
  roomImages,
  propertyImage,
  propertyName,
  name,
  roomType,
}: {
  roomImages: string[];
  propertyImage: string | null;
  propertyName: string;
  name: string;
  roomType: string;
}) {
  const roomMedia = roomImages.map<GalleryItem>((src, index) => ({
    src,
    label: "Exact room photo",
    alt: `${name}, exact room photo ${index + 1}`,
  }));
  const media =
    propertyImage && !roomImages.includes(propertyImage)
      ? [
          ...roomMedia,
          {
            src: propertyImage,
            label: "Property overview" as const,
            alt: `${propertyName} property overview`,
          },
        ]
      : roomMedia;
  const [selected, setSelected] = useState(0);
  const [expanded, setExpanded] = useState(false);
  const active = media[selected];

  useEffect(() => {
    if (!expanded) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setExpanded(false);
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [expanded]);

  if (!active) {
    return (
      <div>
        <RoomVisual name={name} roomType={roomType} className="aspect-[5/4] min-h-80" />
        <div className="border-t border-black/10 bg-white/55 px-5 py-4 text-xs leading-5 text-black/60">
          Real room photos have not been uploaded yet. Ask the concierge for more detail or request
          a viewing before deciding.
        </div>
      </div>
    );
  }

  const showPrevious = () => setSelected((current) => (current - 1 + media.length) % media.length);
  const showNext = () => setSelected((current) => (current + 1) % media.length);

  return (
    <div className="relative bg-[#ded6c6]">
      <div className="relative">
        <div key={active.src} className="motion-gallery-image">
          <RoomVisual
            image={active.src}
            name={active.alt}
            roomType={roomType}
            className="aspect-[5/4] min-h-80"
          />
        </div>
        <div className="absolute left-4 top-4 rounded-full bg-black/80 px-3 py-1.5 text-[10px] font-medium uppercase tracking-[0.14em] text-white backdrop-blur">
          {active.label}
        </div>
        <button
          type="button"
          onClick={() => setExpanded(true)}
          className="absolute bottom-4 right-4 rounded-full border border-white/60 bg-white/90 px-4 py-2 text-xs font-medium text-black shadow-sm backdrop-blur hover:bg-white"
        >
          View immersive gallery
        </button>
      </div>

      <div className="border-t border-black/10 bg-white/55 px-5 py-4 text-xs leading-5 text-black/60">
        {roomImages.length > 0 ? (
          <>
            Room photos show this exact room.{" "}
            {propertyImage ? "The property overview is labelled separately." : ""}
          </>
        ) : (
          <>This is a property overview, not the exact room. Exact room photos are still needed.</>
        )}
      </div>

      {media.length > 1 ? (
        <div className="grid grid-cols-4 gap-3 p-3" aria-label="Room and property photos">
          {media.map((item, index) => (
            <button
              key={`${item.label}-${item.src}`}
              type="button"
              onClick={() => setSelected(index)}
              aria-label={`Show ${item.label.toLowerCase()} ${index + 1}`}
              aria-pressed={selected === index}
              className={`relative overflow-hidden rounded-lg border-2 ${
                selected === index ? "border-black" : "border-transparent"
              }`}
            >
              <RoomVisual
                image={item.src}
                name={item.alt}
                roomType={roomType}
                className="aspect-square"
              />
              <span className="absolute inset-x-0 bottom-0 bg-black/65 px-2 py-1 text-[9px] uppercase tracking-wide text-white">
                {item.label === "Exact room photo" ? "Room" : "Property"}
              </span>
            </button>
          ))}
        </div>
      ) : null}

      {expanded ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`${name} immersive photo gallery`}
          className="motion-backdrop fixed inset-0 z-50 flex flex-col bg-[#111]/95 p-4 text-white sm:p-8"
        >
          <div className="mb-4 flex items-center justify-between gap-4">
            <div>
              <div className="text-[10px] uppercase tracking-[0.18em] text-white/55">
                {active.label}
              </div>
              <div className="mt-1 font-medium">{name}</div>
            </div>
            <button
              type="button"
              onClick={() => setExpanded(false)}
              className="rounded-full border border-white/30 px-4 py-2 text-sm hover:bg-white/10"
              aria-label="Close immersive gallery"
            >
              Close
            </button>
          </div>
          <div className="relative flex min-h-0 flex-1 items-center justify-center overflow-hidden rounded-2xl bg-black">
            {/* Uploaded property media uses signed URLs whose hosts change, so a native image is required. */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={active.src} alt={active.alt} className="h-full w-full object-contain" />
            {media.length > 1 ? (
              <>
                <button
                  type="button"
                  onClick={showPrevious}
                  className="absolute left-3 rounded-full bg-black/60 px-4 py-3 text-lg hover:bg-black/80"
                  aria-label="Previous photo"
                >
                  ←
                </button>
                <button
                  type="button"
                  onClick={showNext}
                  className="absolute right-3 rounded-full bg-black/60 px-4 py-3 text-lg hover:bg-black/80"
                  aria-label="Next photo"
                >
                  →
                </button>
              </>
            ) : null}
          </div>
          <div className="mt-4 flex items-center justify-between text-xs text-white/60">
            <span>Uploaded by {propertyName}</span>
            <span>
              {selected + 1} / {media.length}
            </span>
          </div>
        </div>
      ) : null}
    </div>
  );
}
