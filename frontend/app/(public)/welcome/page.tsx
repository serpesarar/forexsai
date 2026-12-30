import type { Metadata } from "next";
import { Landing } from "@/components/welcome/Landing";

export const metadata: Metadata = {
  title: { absolute: "ForexsAI | Read the market with six models at once" },
  description: "Model-assisted analysis, signals and tracked outcomes for the NASDAQ 100, DAX, gold and oil.",
  alternates: { canonical: "/welcome" },
};

export default function Page() {
  return <Landing />;
}
