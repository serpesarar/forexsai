import type { Metadata } from "next";
import { DemoView } from "@/components/site/views";

export const metadata: Metadata = {
  title: { absolute: "Sample screen | ForexsAI" },
  description: "See how a ForexsAI signal looks and how to read it.",
  alternates: { canonical: "/demo" },
};

export default function Page() {
  return <DemoView />;
}
