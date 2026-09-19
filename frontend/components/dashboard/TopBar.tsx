import { logoutAction } from "@/lib/actions";

export function TopBar({ email, role }: { email: string; role: string }) {
  return (
    <header className="flex h-14 items-center justify-between border-b border-border bg-background px-6">
      <div>
        <span className="text-sm text-muted-foreground">Signed in as</span>{" "}
        <span className="text-sm font-medium">{email}</span>{" "}
        <span className="ml-2 rounded-full border border-border px-2 py-0.5 text-xs uppercase tracking-wide text-muted-foreground">
          {role}
        </span>
      </div>
      <form action={logoutAction}>
        <button
          type="submit"
          className="rounded-md border border-border px-3 py-1.5 text-sm hover:bg-secondary"
        >
          Log out
        </button>
      </form>
    </header>
  );
}
