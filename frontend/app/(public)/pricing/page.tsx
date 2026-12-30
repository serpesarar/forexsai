import type { Metadata } from "next";
import { PricingView } from "@/components/site/views";

export const metadata: Metadata = {
  title: { absolute: "Pricing | ForexsAI" },
  description: "ForexsAI is free during early access. No card required.",
  alternates: { canonical: "/pricing" },
};

export default function Page() {
  return <PricingView />;
}
