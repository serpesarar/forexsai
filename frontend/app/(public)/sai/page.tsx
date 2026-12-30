import type { Metadata } from "next";
import { SaiStory } from "@/components/site/SaiStory";

export const metadata: Metadata = {
  title: { absolute: "Sai'nin hikâyesi | ForexSAI" },
  description: "Boynuzu mum olan gergedan Sai: piyasayı itmeye çalıştı, boynuzu kırıldı, sonra okumayı öğrendi.",
  alternates: { canonical: "/sai" },
};

export default function Page() {
  return <SaiStory />;
}
