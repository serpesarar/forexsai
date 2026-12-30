import type { Metadata } from "next";
import { Suspense } from "react";
import { SignupView } from "@/components/site/authViews";

export const metadata: Metadata = { title: { absolute: "Create an account | ForexSAI" } };

export default function Page() {
  return (
    <Suspense>
      <SignupView />
    </Suspense>
  );
}
