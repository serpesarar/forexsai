import type { Metadata } from "next";
import { FeaturesView } from "@/components/site/views";

export const metadata: Metadata = {
  title: { absolute: "Features | ForexsAI" },
  description: "Six models, multiple timeframes, price bands, news and tracked signal outcomes on one screen.",
  alternates: { canonical: "/features" },
};

export default function Page() {
  return <FeaturesView />;
}
