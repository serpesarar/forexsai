import type { Metadata } from "next";
import { Suspense } from "react";
import { ResetPasswordView } from "@/components/site/authViews";

export const metadata: Metadata = { title: { absolute: "Choose a new password | ForexsAI" }, robots: { index: false } };

export default function Page() {
  return (
    <Suspense>
      <ResetPasswordView />
    </Suspense>
  );
}
