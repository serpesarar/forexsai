import type { Metadata } from "next";
import { Suspense } from "react";
import { LoginView } from "@/components/site/authViews";

export const metadata: Metadata = { title: { absolute: "Log in | ForexsAI" } };

export default function Page() {
  return (
    <Suspense>
      <LoginView />
    </Suspense>
  );
}
