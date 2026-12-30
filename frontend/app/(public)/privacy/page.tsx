import type { Metadata } from "next";
import { LegalView } from "@/components/site/LegalView";

export const metadata: Metadata = {
  title: { absolute: "Privacy policy | ForexsAI" },
  description: "What data ForexsAI keeps, why, and how to use your rights.",
  alternates: { canonical: "/privacy" },
};

export default function Page() {
  return <LegalView doc="privacy" />;
}
