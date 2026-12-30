import type { Metadata } from "next";
import { SaiStory } from "@/components/site/SaiStory";

export const metadata: Metadata = {
  title: { absolute: "Neden gergedan? | ForexSAI" },
  description: "Boğa ve ayı baştan taraf tutar, Sai kanıta bakar. ForexSAI'nin adı, gri gergedan ve dört trader kuralı.",
  alternates: { canonical: "/sai" },
};

export default function Page() {
  return <SaiStory />;
}
