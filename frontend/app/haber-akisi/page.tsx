"use client";

import NewsFeedPanel from "@/components/NewsFeedPanel";
import { useNeuralLocale } from "@/components/neural/i18n";
import { PageShell } from "@/components/ui/PageShell";

export default function NewsFeedPage() {
  const { L } = useNeuralLocale();
  return (
    <PageShell narrow title={L("Neler oluyor?", "What's happening?")}
      subtitle={L("Pek çok kaynağı aynı anda izliyoruz. Haber gelir gelmez burada.", "We watch many sources at once. News shows up here as soon as it lands.")}>
      <NewsFeedPanel />
    </PageShell>
  );
}
