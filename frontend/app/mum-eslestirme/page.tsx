"use client";

import dynamic from "next/dynamic";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { useNeuralLocale } from "@/components/neural/i18n";
import { PageShell } from "@/components/ui/PageShell";

// Sayı biçimi cihazın diline bağlı; sunucuda üretilirse tarayıcıyla uyuşmaz
const CandleSimilarityPanel = dynamic(() => import("@/components/CandleSimilarityPanel"), { ssr: false });
const TimeMachinePanel = dynamic(() => import("@/components/TimeMachinePanel"), { ssr: false });

function Inner() {
  const { L } = useNeuralLocale();
  const symbol = (useSearchParams().get("symbol") ?? "NDX").toUpperCase();
  return (
    <PageShell title={L("Bu grafiği daha önce gördük mü?", "Have we seen this chart before?")}
      subtitle={L("Bugünkü şekle en çok benzeyen eski günleri buluyor, sonrasında ne olduğunu gösteriyoruz. Geçmiş kendini birebir tekrar etmez.", "We find past days that look most like today and show what came next. History never repeats exactly.")}>
      <CandleSimilarityPanel initialSymbol={symbol} />
      <div className="mt-16"><TimeMachinePanel initialSymbol={symbol} /></div>
    </PageShell>
  );
}

export default function CandleSimilarityPage() {
  return <Suspense fallback={null}><Inner /></Suspense>;
}
