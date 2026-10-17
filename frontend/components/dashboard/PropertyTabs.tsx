import Link from "next/link";

export function PropertyTabs({
  propertyId,
  active,
  counts,
}: {
  propertyId: string;
  active: "rooms" | "capture" | "documents" | "settings";
  counts?: { rooms?: number; documents?: number };
}) {
  const tabs: {
    key: "rooms" | "capture" | "documents" | "settings";
    label: string;
    href: string;
    count?: number;
  }[] = [
    {
      key: "rooms",
      label: "Rooms",
      href: `/dashboard/properties/${propertyId}`,
      count: counts?.rooms,
    },
    {
      key: "capture",
      label: "3D capture",
      href: `/dashboard/properties/${propertyId}/capture`,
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
      href: `/dashboard/properties/${propertyId}/settings`,
    },
  ];

  return (
    <nav className="flex gap-4 border-b border-border">
      {tabs.map((t) => (
        <Link
          key={t.key}
          href={t.href}
          aria-current={t.key === active ? "page" : undefined}
          className={
            t.key === active
              ? "border-b-2 border-primary px-1 pb-2 text-sm font-medium"
              : "px-1 pb-2 text-sm text-muted-foreground hover:text-foreground"
          }
        >
          {t.label}
          {typeof t.count === "number" ? ` (${t.count})` : ""}
        </Link>
      ))}
    </nav>
  );
}
