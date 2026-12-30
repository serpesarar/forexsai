import type { Metadata } from "next";
import { AboutView } from "@/components/site/views";

export const metadata: Metadata = {
  title: { absolute: "About | ForexSAI" },
  description: "Why ForexSAI shows the reasoning and the outcome beside every signal.",
  alternates: { canonical: "/about" },
};

export default function Page() {
  return <AboutView />;
}
