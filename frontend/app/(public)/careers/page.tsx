import type { Metadata } from "next";
import { CareersView } from "@/components/site/views";

export const metadata: Metadata = {
  title: { absolute: "Careers | ForexsAI" },
  description: "Work with ForexsAI on software, machine learning and quantitative research.",
  alternates: { canonical: "/careers" },
};

export default function Page() {
  return <CareersView />;
}
