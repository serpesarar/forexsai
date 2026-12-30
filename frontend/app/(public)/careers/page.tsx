import type { Metadata } from "next";
import { CareersView } from "@/components/site/views";

export const metadata: Metadata = {
  title: { absolute: "Careers | ForexSAI" },
  description: "Work with ForexSAI on software, machine learning and quantitative research.",
  alternates: { canonical: "/careers" },
};

export default function Page() {
  return <CareersView />;
}
