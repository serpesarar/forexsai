import type { Metadata } from "next";
import { Suspense } from "react";
import { VerifyEmailView } from "@/components/site/authViews";

export const metadata: Metadata = { title: { absolute: "Verify your email | ForexSAI" }, robots: { index: false } };

export default function Page() {
  return (
    <Suspense>
      <VerifyEmailView />
    </Suspense>
  );
}
