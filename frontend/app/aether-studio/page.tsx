"use client";

import dynamic from "next/dynamic";
import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { useNeuralLocale } from "@/components/neural/i18n";
import type { AetherTimeframe, CanonicalSymbol } from "@/components/aether/types";

// Sayılar cihazın diline göre yazıldığı için grafik yalnız tarayıcıda çizilir.
const AetherChartStudio = dynamic(() => import("@/components/aether/AetherChartStudio").then((m) => m.AetherChartStudio), { ssr: false });

const VALID_TF: AetherTimeframe[] = ["5m", "15m", "30m", "1h", "4h", "1d"];

function AetherStudioInner() {
  const { L } = useNeuralLocale();
  const searchParams = useSearchParams();
  const sym = searchParams.get("symbol") || undefined;
  const rawTf = searchParams.get("tf") || searchParams.get("timeframe");
  const tf = rawTf && VALID_TF.includes(rawTf as AetherTimeframe) ? (rawTf as AetherTimeframe) : undefined;

  return (
    <div data-aether-fullscreen="true" className="h-[100dvh] w-screen overflow-hidden bg-canvas">
      <h1 className="sr-only">{L("Canlı grafik", "Live chart")}</h1>
      <AetherChartStudio externalSymbol={sym as CanonicalSymbol | undefined} externalTimeframe={tf} />
    </div>
  );
}

export default function AetherStudioPage() {
  return (
    <Suspense fallback={<div data-aether-fullscreen="true" className="h-[100dvh] w-screen overflow-hidden bg-canvas" />}>
      <AetherStudioInner />
    </Suspense>
  );
}
