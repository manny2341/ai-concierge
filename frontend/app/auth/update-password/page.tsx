import { redirect } from "next/navigation";
import { updatePasswordAction } from "@/lib/actions";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { UpdatePasswordForm } from "./update-password-form";

export const dynamic = "force-dynamic";

export default async function UpdatePasswordPage() {
  const supabase = await createSupabaseServerClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) redirect("/forgot-password?error=The recovery link has expired");

  return <UpdatePasswordForm action={updatePasswordAction} />;
}
