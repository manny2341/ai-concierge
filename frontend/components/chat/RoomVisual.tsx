export function RoomVisual({
  image,
  name,
  roomType,
  className = "aspect-[4/3]",
}: {
  image?: string | null;
  name: string;
  roomType: string;
  className?: string;
}) {
  if (image) {
    return (
      // Signed R2 URLs have a dynamic hostname/path, so the native image keeps them reliable.
      // eslint-disable-next-line @next/next/no-img-element
      <img src={image} alt={name} className={`${className} w-full object-cover`} />
    );
  }

  return (
    <div
      className={`${className} relative flex w-full items-end overflow-hidden bg-[linear-gradient(135deg,#e8e0d1_0%,#f7f4ed_48%,#c9bba3_100%)] p-5`}
      role="img"
      aria-label={`${name} photo coming soon`}
    >
      <div className="absolute -right-12 -top-12 h-40 w-40 rounded-full border border-black/10" />
      <div className="absolute right-10 top-10 h-20 w-20 rounded-full bg-white/30" />
      <div>
        <div className="text-[10px] uppercase tracking-[0.18em] text-black/45">
          Photo coming soon
        </div>
        <div className="mt-1 text-lg font-medium capitalize text-black/70">
          {roomType.replaceAll("_", " ")}
        </div>
      </div>
    </div>
  );
}
