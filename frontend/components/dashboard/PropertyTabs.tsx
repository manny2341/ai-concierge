import Link from "next/link";

export function PropertyTabs({
  propertyId,
  active,
  counts,
}: {
  propertyId: string;
  active: "rooms" | "documents" | "settings";
  counts?: { rooms?: number; documents?: number };
}) {
  const tabs: { key: "rooms" | "documents" | "settings"; label: string; href: string; count?: number; stub?: boolean }[] = [
    {
      key: "rooms",
      label: "Rooms",
      href: `/dashboard/properties/${propertyId}`,
      count: counts?.rooms,
    },
    {
      key: "documents",
      label: "Documents",
      href: `/dashboard/properties/${propertyId}/documents`,
      count: counts?.documents,
    },
    {
      key: "settings",
      label: "Settings",
      href: `/dashboard/properties/${propertyId}`,
      stub: true,
    },
  ];

  return (
    <nav className="flex gap-4 border-b border-border">
      {tabs.map((t) =>
        t.stub ? (
          <span
            key={t.key}
            className="cursor-not-allowed px-1 pb-2 text-sm text-muted-foreground"
          >
            {t.label} (soon)
          </span>
        ) : (
          <Link
            key={t.key}
            href={t.href}
            className={
              t.key === active
                ? "border-b-2 border-primary px-1 pb-2 text-sm font-medium"
                : "px-1 pb-2 text-sm text-muted-foreground hover:text-foreground"
            }
          >
            {t.label}
            {typeof t.count === "number" ? ` (${t.count})` : ""}
          </Link>
        ),
      )}
    </nav>
  );
}
