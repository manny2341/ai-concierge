import Link from "next/link";
import { apiFetch, type PropertyJson } from "@/lib/api";
import { requireSession } from "@/lib/session";

export default async function PropertiesPage() {
  const session = await requireSession();
  const properties = await apiFetch<PropertyJson[]>("/properties", { token: session.token });

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Properties</h1>
          <p className="text-sm text-muted-foreground">
            {properties.length} propert{properties.length === 1 ? "y" : "ies"}
          </p>
        </div>
        <Link
          href="/dashboard/properties/new"
          className="inline-flex h-10 items-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-90"
        >
          + Add property
        </Link>
      </div>

      {properties.length === 0 ? (
        <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
          No properties yet. Add one to get started.
        </div>
      ) : (
        <div className="grid gap-3">
          {properties.map((p) => (
            <Link
              key={p.id}
              href={`/dashboard/properties/${p.id}`}
              className="block rounded-lg border border-border bg-background p-4 hover:border-primary hover:shadow-sm"
            >
              <div className="flex items-start justify-between">
                <div>
                  <div className="font-semibold">{p.name}</div>
                  <div className="mt-1 text-xs text-muted-foreground">
                    <span className="uppercase">{p.type.replace("_", " ")}</span>
                    {p.city ? <> · {p.city}</> : null}
                    {p.postcode ? <> · {p.postcode}</> : null}
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-xs text-muted-foreground">Rooms</div>
                  <div className="text-lg font-semibold">{p.room_count}</div>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
