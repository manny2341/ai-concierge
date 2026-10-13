import { redirect } from "next/navigation";
import { loginAction } from "@/lib/actions";
import { readSession } from "@/lib/session";
import { LoginForm } from "./login-form";

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  if (await readSession()) redirect("/dashboard");
  const { error } = await searchParams;
  return <LoginForm action={loginAction} initialError={error} />;
}
