import { redirect } from "next/navigation";
import { signupAction } from "@/lib/actions";
import { readSession } from "@/lib/session";
import { SignupForm } from "./signup-form";

export default async function SignupPage() {
  if (await readSession()) redirect("/dashboard");
  return <SignupForm action={signupAction} />;
}
