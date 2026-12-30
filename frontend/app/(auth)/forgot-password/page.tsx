import type { Metadata } from "next";
import { Suspense } from "react";
import { ForgotPasswordView } from "@/components/site/authViews";

export const metadata: Metadata = { title: { absolute: "Forgot password | ForexSAI" }, robots: { index: false } };

export default function Page() {
  return (
    <Suspense>
      <ForgotPasswordView />
    </Suspense>
  );
}
