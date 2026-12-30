import type { Metadata } from "next";
import { PricingView } from "@/components/site/views";

export const metadata: Metadata = {
  title: { absolute: "Pricing | ForexSAI" },
  description: "ForexSAI is free during early access. No card required.",
  alternates: { canonical: "/pricing" },
};

export default function Page() {
  return <PricingView />;
}
