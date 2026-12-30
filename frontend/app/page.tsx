"use client";

/**
 * Ana ekran. İki görünümü var: piyasa şeridi, büyük grafik ve altı modelin görüşü; ya da tüm piyasalar.
 * Kısayollar: G görünümü değiştirir, 1–6 takip listesindeki sıraya gider, ⌘K arama açar.
 * Telefonda grafik ekranı kaplar, piyasa seçimi grafiğin kendi seçicisine, görüşler tek satıra iner.
 */
import dynamic from "next/dynamic";
import Link from "next/link";
import { CandlestickChart, ChevronRight, List } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import AuthGuard from "@/components/AuthGuard";
import { useFavoriteSymbols } from "@/components/aether/SymbolPickerPopover";
import type { CanonicalSymbol } from "@/components/aether/types";
import { SaiLoader } from "@/components/feedback/SaiLoader";
import { Greeting } from "@/components/home/Greeting";
import { MarketRibbon } from "@/components/home/MarketRibbon";
import { MarketsView } from "@/components/home/MarketsView";
import { ModelCockpit, ModelStrip } from "@/components/home/ModelCockpit";
import { useHomeMarkets } from "@/components/home/useHomeMarkets";
import NeuralNav, { type HomeViewMode } from "@/components/neural/NeuralNav";
import { useNeuralLocale } from "@/components/neural/i18n";
import { Segmented } from "@/components/ui/Segmented";
import { signalSlug } from "@/lib/market/names";

function ChartLoading() {
  const { L } = useNeuralLocale();
  return (
    <div role="status" className="flex h-full w-full flex-col items-center justify-center gap-3 bg-panel text-[15px] text-ink-2">
      <SaiLoader size={64} />
      {L("Grafik hazırlanıyor", "Getting the chart ready")}
    </div>
  );
}

const AetherChartStudio = dynamic(() => import("@/components/aether/AetherChartStudio").then((m) => m.AetherChartStudio), { ssr: false, loading: ChartLoading });

const STORAGE_KEY = "forexsai_home_workspace_v1";
const MAX_LIST = 8;

function HomeInner() {
  const { L } = useNeuralLocale();
  const { registry, quotes, failed } = useHomeMarkets();
  const { favorites, toggleFavorite } = useFavoriteSymbols();

  const [viewMode, setViewMode] = useState<HomeViewMode>("chart");
  const [activeSymbol, setActiveSymbol] = useState<CanonicalSymbol>("NDX.INDX");
  const [modelsOpen, setModelsOpen] = useState(true);
  const [restored, setRestored] = useState(false);

  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "{}");
      if (saved.viewMode === "chart" || saved.viewMode === "command") setViewMode(saved.viewMode);
      if (typeof saved.activeSymbol === "string" && saved.activeSymbol.trim()) setActiveSymbol(saved.activeSymbol);
      if (typeof saved.modelsOpen === "boolean") setModelsOpen(saved.modelsOpen);
    } catch {
      // bozuk ya da erişilemeyen kayıt: varsayılanlarla devam
    }
    setRestored(true);
  }, []);

  useEffect(() => {
    if (!restored) return;
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ viewMode, activeSymbol, modelsOpen }));
    } catch {
      // gizli pencerede kayıt kapalı olabilir
    }
  }, [restored, viewMode, activeSymbol, modelsOpen]);

  const listed = useMemo(() => {
    const pinned = registry.filter((i) => favorites.includes(i.symbol)).slice(0, MAX_LIST);
    const active = registry.find((i) => i.symbol === activeSymbol);
    return !active || pinned.includes(active) ? pinned : [...pinned.slice(0, MAX_LIST - 1), active];
  }, [registry, favorites, activeSymbol]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      if (e.metaKey || e.ctrlKey || e.altKey || el?.closest?.("input, textarea, select, [contenteditable='true'], [role='dialog']")) return;
      if (e.key.toLowerCase() === "g") {
        e.preventDefault();
        setViewMode((v) => (v === "chart" ? "command" : "chart"));
      } else if (e.key >= "1" && e.key <= "6") {
        const target = listed[Number(e.key) - 1];
        if (target) setActiveSymbol(target.symbol);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [listed]);

  const openInChart = useCallback((symbol: CanonicalSymbol) => {
    setActiveSymbol(symbol);
    setViewMode("chart");
    window.scrollTo({ top: 0 });
  }, []);

  const chart = viewMode === "chart";
  const slug = signalSlug(activeSymbol);

  // Görüşler ya yan panelde ya tek satırda durur; ikisi birden veri çekmesin diye yalnız biri kurulur.
  const [wide, setWide] = useState<boolean | null>(null);
  useEffect(() => {
    const mq = window.matchMedia("(min-width: 1280px)");
    const sync = () => setWide(mq.matches);
    sync();
    mq.addEventListener("change", sync);
    return () => mq.removeEventListener("change", sync);
  }, []);

  // Telefon ve tablette grafik ekranın sahibidir: arkadaki sayfa kaymamalı.
  useEffect(() => {
    document.documentElement.classList.toggle("chart-lock", chart);
    if (chart) window.scrollTo(0, 0);
    return () => document.documentElement.classList.remove("chart-lock");
  }, [chart]);

  const view = (className: string) => (
    <Segmented<HomeViewMode>
      className={className}
      labelClassName="md:max-lg:sr-only"
      label={L("Görünüm", "View")}
      value={viewMode}
      onChange={setViewMode}
      options={[
        { value: "chart", label: L("Grafik", "Chart"), icon: <CandlestickChart size={17} className="max-[359px]:hidden" aria-hidden /> },
        { value: "command", label: L("Tüm piyasalar", "All markets"), icon: <List size={17} className="max-[359px]:hidden" aria-hidden /> },
      ]}
    />
  );

  const next = [
    { href: "/news-correlation", title: L("Hangi haber fiyatı oynattı?", "Which news moved the price?"), note: L("Haberleri grafikteki hareketle yan yana koyar", "Puts headlines next to the moves on the chart") },
    { href: "/calendar", title: L("Bu hafta ne açıklanacak?", "What's due this week?"), note: L("Enflasyon, istihdam ve faiz kararları", "Inflation, jobs and rate decisions") },
    { href: "/oil", title: L("Petrol tankerleri nerede?", "Where are the oil tankers?"), note: L("Boğazlardan geçen gemiler, canlı haritada", "Ships passing the straits, on a live map") },
  ];

  return (
    <div
      className={`bg-canvas text-ink ${
        chart
          ? "flex h-[calc(100dvh-68px-env(safe-area-inset-top)-env(safe-area-inset-bottom))] flex-col overflow-hidden md:h-[calc(100dvh-env(safe-area-inset-top)-env(safe-area-inset-bottom))] lg:block lg:h-auto lg:min-h-screen lg:overflow-visible"
          : "min-h-screen"
      }`}
    >
      <NeuralNav>{view("")}</NeuralNav>

      {chart ? (
        <main id="icerik" tabIndex={-1} className="flex min-h-0 flex-1 flex-col !p-0 outline-none lg:block">
          <div className="mx-auto hidden max-w-[1760px] px-6 py-3 lg:block">
            <MarketRibbon items={listed} quotes={quotes} active={activeSymbol} onSelect={setActiveSymbol} onBrowse={() => setViewMode("command")}>
              <Greeting compact symbol={activeSymbol} quote={quotes[activeSymbol]} />
            </MarketRibbon>
          </div>
          {wide === false && slug && <ModelStrip symbol={activeSymbol} slug={slug} />}
          <div className="mx-auto flex min-h-0 w-full max-w-[1760px] flex-1 gap-3 lg:h-[calc(100dvh-65px-108px-60px-16px)] xl:h-[calc(100dvh-65px-108px-16px)] lg:max-h-[1100px] lg:min-h-[520px] xl:min-h-[580px] lg:flex-none lg:px-6">
            <section aria-label={L("Grafik", "Chart")} className="min-h-0 min-w-0 flex-1 overflow-hidden border-line/[0.1] lg:rounded-3xl lg:border">
              <AetherChartStudio embedded externalSymbol={activeSymbol} onSymbolChange={setActiveSymbol} />
            </section>
            {wide && slug && <ModelCockpit symbol={activeSymbol} slug={slug} open={modelsOpen} onOpenChange={setModelsOpen} />}
          </div>
          <section aria-label={L("Merak edersen", "If you're curious")} className="mx-auto hidden w-full max-w-[1760px] px-6 pb-12 pt-10 lg:block">
            <h2 className="mb-3 font-display text-xl font-bold">{L("Merak edersen", "If you're curious")}</h2>
            <div className="grid gap-3 lg:grid-cols-3">
              {next.map((n) => (
                <Link key={n.href} href={n.href} className="group flex min-h-[88px] items-center gap-3 rounded-3xl bg-panel px-5 py-4 transition-colors hover:bg-raised">
                  <span className="flex-1">
                    <span className="block text-[17px] font-semibold">{n.title}</span>
                    <span className="mt-0.5 block text-[15px] text-ink-2">{n.note}</span>
                  </span>
                  <ChevronRight size={20} className="shrink-0 text-ink-3 transition-transform group-hover:translate-x-1" aria-hidden />
                </Link>
              ))}
            </div>
          </section>
        </main>
      ) : (
        <main id="icerik" tabIndex={-1} className="mx-auto max-w-[1240px] !px-4 !pb-12 !pt-5 outline-none md:!px-6">
          <div className="mb-6">
            <Greeting symbol={activeSymbol} quote={quotes[activeSymbol]} />
          </div>
          <MarketsView registry={registry} quotes={quotes} favorites={favorites} onToggleFavorite={toggleFavorite} onOpen={openInChart} failed={failed} />
        </main>
      )}
    </div>
  );
}

export default function HomePage() {
  return (
    <AuthGuard>
      <HomeInner />
    </AuthGuard>
  );
}
