import type { Metadata } from "next";
import { DemoView } from "@/components/site/views";

export const metadata: Metadata = {
  title: { absolute: "Sample screen | ForexSAI" },
  description: "See how a ForexSAI signal looks and how to read it.",
  alternates: { canonical: "/demo" },
};

export default function Page() {
  return <DemoView />;
}
