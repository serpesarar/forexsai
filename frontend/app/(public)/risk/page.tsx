import type { Metadata } from "next";
import { LegalView } from "@/components/site/LegalView";

export const metadata: Metadata = {
  title: { absolute: "Risk disclosure | ForexSAI" },
  description: "The risks of leveraged trading and the limits of model signals.",
  alternates: { canonical: "/risk" },
};

export default function Page() {
  return <LegalView doc="risk" />;
}
