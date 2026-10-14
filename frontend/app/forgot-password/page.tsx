import Link from "next/link";
import { requestPasswordResetAction } from "@/lib/actions";
import { ForgotPasswordForm } from "./reset-form";

export default async function ForgotPasswordPage({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  const { error } = await searchParams;
  return (
    <ForgotPasswordForm
      action={requestPasswordResetAction}
      initialError={error}
      footer={
        <>
          Remembered it?{" "}
          <Link href="/login" className="underline">
            Return to login
          </Link>
        </>
      }
    />
  );
}
