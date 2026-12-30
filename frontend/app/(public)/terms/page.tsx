import type { Metadata } from "next";
import { LegalView } from "@/components/site/LegalView";

export const metadata: Metadata = {
  title: { absolute: "Terms of use | ForexSAI" },
  description: "The rules that apply when you use ForexSAI.",
  alternates: { canonical: "/terms" },
};

export default function Page() {
  return <LegalView doc="terms" />;
}
