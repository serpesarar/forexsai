import type { Metadata } from "next";
import { LegalView } from "@/components/site/LegalView";

export const metadata: Metadata = {
  title: { absolute: "Privacy policy | ForexSAI" },
  description: "What data ForexSAI keeps, why, and how to use your rights.",
  alternates: { canonical: "/privacy" },
};

export default function Page() {
  return <LegalView doc="privacy" />;
}
