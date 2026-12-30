"use client";

import dynamic from "next/dynamic";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { useNeuralLocale } from "@/components/neural/i18n";
import { PageShell } from "@/components/ui/PageShell";

// Sayı biçimi cihazın diline bağlı; sunucuda üretilirse tarayıcıyla uyuşmaz
const ProbabilityEnginePanel = dynamic(() => import("@/components/nom/ProbabilityEnginePanel"), { ssr: false });

function Inner() {
  const { L } = useNeuralLocale();
  return (
    <PageShell title={L("Nasdaq önce nereye değer?", "Where does the Nasdaq go first?")}
      subtitle={L("Şu andan başlayan iki hayali plan: biri yukarı, biri aşağı. Hangisinin hedefine ne kadar olasılıkla varacağını hesaplıyoruz.", "Two imaginary plans starting now, one up and one down. We work out how likely each is to reach its target.")}>
      <ProbabilityEnginePanel asof={useSearchParams().get("asof")} />
    </PageShell>
  );
}

export default function ProbabilityEnginePage() {
  return <Suspense fallback={null}><Inner /></Suspense>;
}
