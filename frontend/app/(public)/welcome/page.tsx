import type { Metadata } from "next";
import { Landing } from "@/components/welcome/Landing";

export const metadata: Metadata = {
  title: { absolute: "ForexSAI | Altı model, tek cevap · Six models, one answer" },
  description: "Altı model Nasdaq 100, DAX, altın ve petrole seninle birlikte bakar. Six models read the Nasdaq 100, DAX, gold and oil with you.",
  alternates: { canonical: "/welcome" },
};

export default function Page() {
  return <Landing />;
}
