import type { Metadata } from "next";
import { AboutView } from "@/components/site/views";

export const metadata: Metadata = {
  title: { absolute: "About | ForexsAI" },
  description: "Why ForexsAI shows the reasoning and the outcome beside every signal.",
  alternates: { canonical: "/about" },
};

export default function Page() {
  return <AboutView />;
}
