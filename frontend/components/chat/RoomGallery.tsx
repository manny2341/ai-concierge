"use client";

import { useState } from "react";
import { RoomVisual } from "./RoomVisual";

export function RoomGallery({
  images,
  name,
  roomType,
}: {
  images: string[];
  name: string;
  roomType: string;
}) {
  const [selected, setSelected] = useState(0);

  if (images.length === 0) {
    return <RoomVisual name={name} roomType={roomType} className="aspect-[5/4] min-h-80" />;
  }

  return (
    <div>
      <RoomVisual
        image={images[selected]}
        name={`${name} photo ${selected + 1}`}
        roomType={roomType}
        className="aspect-[5/4] min-h-80"
      />
      {images.length > 1 ? (
        <div className="mt-3 grid grid-cols-4 gap-3" aria-label="Room photos">
          {images.map((image, index) => (
            <button
              key={image}
              type="button"
              onClick={() => setSelected(index)}
              aria-label={`Show photo ${index + 1} of ${name}`}
              aria-pressed={selected === index}
              className={`overflow-hidden rounded-lg border-2 ${
                selected === index ? "border-black" : "border-transparent"
              }`}
            >
              <RoomVisual
                image={image}
                name={`${name} thumbnail ${index + 1}`}
                roomType={roomType}
                className="aspect-square"
              />
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}
