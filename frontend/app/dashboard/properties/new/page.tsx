import { createPropertyAction } from "@/lib/actions";
import { PropertyForm } from "./property-form";

export default function NewPropertyPage() {
  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="mb-6 text-2xl font-semibold tracking-tight">Add property</h1>
      <PropertyForm action={createPropertyAction} submitLabel="Create property" />
    </div>
  );
}
