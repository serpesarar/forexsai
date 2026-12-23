"use client";

/**
 * ForexSAI Unified Chart-First Command Portal (19 Instruments · A + B + C + D + E)
 * - Scene 1 (Default Landing): Pinned Favorite Live Strip + ⌘K Market Picker (19 symbols) ->
 *   Embedded Aether Studio (Space Black Matte Chart + News Sidebar) -> Apple Bento Module Dock.
 * - Scene 2 (Smooth Morph via Top Switch or `G` key): Categorized Command Center across all
 *   19 live MT5 instruments (Indices, Forex, Crypto, Metals & Energy) + 4 quick-access modules.
 * - Persists active symbol, view mode, and favorite watchlist in localStorage; 100% TR/EN.
 */

import Link from "next/link";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRight,
  ArrowUpRight,
  CandlestickChart,
  ChevronDown,
  LineChart,
  Maximize2,
  Newspaper,
  Radar,
  Ship,
  Star,
} from "lucide-react";

import AuthGuard from "@/components/AuthGuard";
import NeuralNav, { type HomeViewMode } from "@/components/neural/NeuralNav";
import { useNeuralLocale } from "@/components/neural/i18n";
import { buildApiUrl } from "@/lib/api/base";
import { DEFAULT_SYMBOL_REGISTRY, formatPrice } from "@/components/aether/chartMath";
import {
  SymbolPickerPopover,
  getAssetAccent,
  matchSymbolCategory,
  useFavoriteSymbols,
  type LiveQuoteEntry,
  type SymbolCategoryKey,
} from "@/components/aether/SymbolPickerPopover";
import type { CanonicalSymbol, SymbolRegistryItem } from "@/components/aether/types";

const AetherChartStudio = dynamic(
  () => import("@/components/aether/AetherChartStudio").then((m) => m.AetherChartStudio),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-full w-full items-center justify-center bg-[#111113] text-ink-2">
        <div className="flex items-center gap-3 rounded-xl border border-white/[0.07] bg-panel px-5 py-3 text-xs font-medium tracking-wide">
          <span className="h-2 w-2 rounded-full bg-info animate-pulse" />
          <span>Aether Studio…</span>
        </div>
      </div>
    ),
  }
);

const HOME_WORKSPACE_STORAGE_KEY = "forexsai_home_workspace_v1";

const NEURAL_SLUGS: Record<string, string> = {
  "NDX.INDX": "ndx",
  "GDAXI.INDX": "dax",
  XAUUSD: "xauusd",
  "USOIL.FOREX": "usoil",
};

const TR_FULL_NAMES: Record<string, string> = {
  XAUUSD: "ALTIN / USD",
  "USOIL.FOREX": "WTI PETROL",
  XAGUSD: "GÜMÜŞ / USD",
  UKOIL: "BRENT PETROL",
  BTCUSD: "BİTCOİN / USD",
  ETHUSD: "ETHEREUM / USD",
  SOLUSD: "SOLANA / USD",
};

function useMarketRegistryAndQuotes(): {
  registry: SymbolRegistryItem[];
  quotes: Record<string, LiveQuoteEntry>;
} {
  const [registry, setRegistry] = useState<SymbolRegistryItem[]>(DEFAULT_SYMBOL_REGISTRY);
  const [quotes, setQuotes] = useState<Record<string, LiveQuoteEntry>>({});

  useEffect(() => {
    let alive = true;
    const loadSymbols = async () => {
      try {
        const res = await fetch(buildApiUrl("/api/aether/symbols"));
        if (!res.ok) return;
        const j = await res.json();
        if (alive && Array.isArray(j?.symbols) && j.symbols.length > 0) {
          // Merge live backend symbols with DEFAULT_SYMBOL_REGISTRY so rolling deploys never drop instruments
          const bySym = new Map<string, SymbolRegistryItem>();
          for (const item of DEFAULT_SYMBOL_REGISTRY) bySym.set(item.symbol.toUpperCase(), item);
          for (const item of j.symbols as SymbolRegistryItem[]) {
            if (item?.symbol) bySym.set(item.symbol.toUpperCase(), item);
          }
          setRegistry(Array.from(bySym.values()));
        }
      } catch {
        // keep DEFAULT_SYMBOL_REGISTRY (19 instruments)
      }
    };
    loadSymbols();
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    let alive = true;
    const loadQuotes = async () => {
      const merged: Record<string, LiveQuoteEntry> = {};
      try {
        const ctrl = new AbortController();
        const t = setTimeout(() => ctrl.abort(), 8000);
        const res = await fetch(buildApiUrl("/api/aether/quotes"), { signal: ctrl.signal });
        clearTimeout(t);
        if (res.ok) {
          const j = await res.json();
          if (j?.quotes && typeof j.quotes === "object") {
            Object.assign(merged, j.quotes);
          }
        }
      } catch {
        // fallback below for core 4
      }

      // Lightweight core-4 fallback if batch quotes didn't populate them
      const missingCore = Object.keys(NEURAL_SLUGS).filter((code) => !merged[code]?.price);
      if (missingCore.length > 0) {
        await Promise.all(
          missingCore.map(async (code) => {
            try {
              const ctrl = new AbortController();
              const t = setTimeout(() => ctrl.abort(), 6000);
              const res = await fetch(buildApiUrl(`/api/data/cached/${encodeURIComponent(code)}`), {
                signal: ctrl.signal,
              });
              clearTimeout(t);
              if (!res.ok) return;
              const j = await res.json();
              const snap = j?.data?.ta_snapshot ?? j?.data ?? {};
              const p = Number(snap?.current_price);
              const chg = Number(snap?.change_pct ?? 0);
              if (Number.isFinite(p) && p > 0) {
                merged[code] = { price: p, change_pct: chg, up: chg >= 0, decimals: 2 };
              }
            } catch {
              // ignore
            }
          })
        );
      }

      if (alive && Object.keys(merged).length > 0) {
        setQuotes((prev) => ({ ...prev, ...merged }));
      }
    };

    loadQuotes();
    const timer = setInterval(loadQuotes, 25_000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, []);

  return { registry, quotes };
}

function CommandSymbolCard({
  item,
  q,
  i,
  isActive,
  isFav,
  onToggleFav,
  onOpenInChart,
}: {
  item: SymbolRegistryItem;
  q?: LiveQuoteEntry;
  i: number;
  isActive: boolean;
  isFav: boolean;
  onToggleFav: (code: CanonicalSymbol) => void;
  onOpenInChart: (code: CanonicalSymbol) => void;
}) {
  const { L } = useNeuralLocale();
  const displayName = TR_FULL_NAMES[item.symbol] ? L(TR_FULL_NAMES[item.symbol], item.full_name) : item.full_name;
  const accent = getAssetAccent(item.asset_class);
  const neuralSlug = NEURAL_SLUGS[item.symbol];

  return (
    <motion.div
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: Math.min(0.24, i * 0.03), duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
      className={`group relative flex flex-col justify-between overflow-hidden rounded-2xl border p-4 transition-all duration-150 ${
        isActive
          ? "border-info/45 bg-panel shadow-[0_0_8px_rgba(94,150,255,0.18)]"
          : "border-white/[0.065] bg-panel hover:border-white/[0.14] hover:bg-raised"
      }`}
    >
      <div className="mb-4 flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="truncate text-[14.5px] font-semibold tracking-tight text-ink">
            {displayName}
          </div>
          <div className="mt-0.5 flex items-center gap-1.5 font-mono text-[10px] tracking-[0.14em] text-ink-3">
            <span className="h-1.5 w-1.5 rounded-full" style={{ background: accent }} />
            <span>{item.symbol}</span>
          </div>
        </div>
        <button
          type="button"
          onClick={() => onToggleFav(item.symbol)}
          title={isFav ? L("Favorilerden çıkar", "Remove from favorites") : L("Üst şeride sabitle", "Pin to top bar")}
          className={`rounded-lg p-1.5 transition cursor-pointer ${
            isFav
              ? "text-warn hover:bg-warn/10"
              : "text-ink-3 hover:bg-white/[0.06] hover:text-ink"
          }`}
        >
          <Star size={14} fill={isFav ? "currentColor" : "none"} />
        </button>
      </div>

      <div className="mb-4">
        <div className="font-mono text-[23px] font-bold tracking-tight text-ink tabular-nums">
          {q && typeof q.price === "number" && q.price > 0 ? formatPrice(q.price, item.decimals) : "—"}
        </div>
        {q && typeof q.change_pct === "number" ? (
          <div className={`mt-1 font-mono text-xs font-medium ${q.change_pct >= 0 ? "text-up" : "text-down"}`}>
            {q.change_pct >= 0 ? "▲ +" : "▼ "}
            {Math.abs(q.change_pct).toFixed(2)}%
          </div>
        ) : (
          <div className="mt-1 font-mono text-[10px] tracking-[0.14em] text-ink-3">
            {L("MT5 CANLI AKIŞ", "MT5 LIVE FEED")}
          </div>
        )}
      </div>

      <div className="flex items-center gap-2 border-t border-white/[0.06] pt-3">
        <button
          type="button"
          onClick={() => onOpenInChart(item.symbol)}
          className="flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-info/35 bg-info/[0.12] px-3 py-1.5 text-[11.5px] font-medium text-ink transition hover:bg-info/[0.22] cursor-pointer"
        >
          <CandlestickChart size={13} className="text-info" />
          <span>{L("Grafikte Aç", "Open Chart")}</span>
        </button>
        {neuralSlug && (
          <Link
            href={`/neural/${neuralSlug}`}
            className="flex items-center gap-1 rounded-lg border border-white/[0.08] bg-white/[0.03] px-2.5 py-1.5 text-[11.5px] font-medium text-ink-2 transition hover:border-white/[0.16] hover:text-ink"
            title={L("Derin Sembol Paneli", "Deep Symbol Panel")}
          >
            <span>{L("Detay", "Details")}</span>
            <ArrowRight size={12} />
          </Link>
        )}
      </div>
    </motion.div>
  );
}

function HomeInner() {
  const { locale, L } = useNeuralLocale();
  const lang = locale === "en" ? "en" : "tr";
  const { registry, quotes } = useMarketRegistryAndQuotes();
  const { favorites, toggleFavorite, isFavorite } = useFavoriteSymbols();
  const bentoRef = useRef<HTMLElement | null>(null);

  const [viewMode, setViewMode] = useState<HomeViewMode>("chart");
  const [activeSymbol, setActiveSymbol] = useState<CanonicalSymbol>("NDX.INDX");
  const [cmdCategory, setCmdCategory] = useState<SymbolCategoryKey>("all");

  useEffect(() => {
    try {
      const raw = localStorage.getItem(HOME_WORKSPACE_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed.viewMode === "chart" || parsed.viewMode === "command") {
          setViewMode(parsed.viewMode);
        }
        if (typeof parsed.activeSymbol === "string" && parsed.activeSymbol.trim()) {
          setActiveSymbol(parsed.activeSymbol);
        }
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(
        HOME_WORKSPACE_STORAGE_KEY,
        JSON.stringify({ viewMode, activeSymbol })
      );
    } catch {
      // ignore
    }
  }, [viewMode, activeSymbol]);

  const stripSymbols = useMemo(() => {
    const pinned = registry.filter((item) => favorites.includes(item.symbol)).slice(0, 6);
    const hasActive = pinned.some((item) => item.symbol === activeSymbol);
    const activeItem = registry.find((item) => item.symbol === activeSymbol);
    if (hasActive || !activeItem) return pinned;
    return [...pinned.slice(0, 5), activeItem];
  }, [registry, favorites, activeSymbol]);

  const commandSymbols = useMemo(
    () => registry.filter((item) => matchSymbolCategory(item, cmdCategory, favorites)),
    [registry, cmdCategory, favorites]
  );

  // Global keyboard shortcuts: G toggles Chart ↔ Command Center; 1-6 switches pinned strip symbols
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || e.metaKey || e.ctrlKey || e.altKey) {
        return;
      }
      if (e.key === "g" || e.key === "G") {
        e.preventDefault();
        setViewMode((prev) => (prev === "chart" ? "command" : "chart"));
      } else if (e.key >= "1" && e.key <= "6") {
        const idx = Number(e.key) - 1;
        if (stripSymbols[idx]) {
          setActiveSymbol(stripSymbols[idx].symbol);
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [stripSymbols]);

  const handleOpenInChart = useCallback((code: CanonicalSymbol) => {
    setActiveSymbol(code);
    setViewMode("chart");
    if (typeof window !== "undefined") {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }, []);

  const scrollToModules = useCallback(() => {
    bentoRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, []);

  const quickModules = [
    {
      href: "/oil",
      icon: <Ship size={17} />,
      title: L("Gemi Haritası", "Ship Map"),
      desc: L(
        "Kanallardan geçen tankerler ve fiziksel petrol piyasası istihbaratı.",
        "Tankers passing key chokepoints and physical oil-market intelligence."
      ),
      accent: "text-up",
    },
    {
      href: "/evolution",
      icon: <Radar size={17} />,
      title: L("Evrim Paneli", "Evolution Panel"),
      desc: L(
        "Sistem haritası, model başarıları, değişiklik akışı ve bekleyen işler.",
        "System map, model performance, change feed and pending backlog."
      ),
      accent: "text-[#9E86F0]",
    },
    {
      href: "/neural/ndx",
      icon: <LineChart size={17} />,
      title: L("Sinyal Haritası", "Signal Map"),
      desc: L(
        "7 modelin mum mum ürettiği canlı sinyal akışı ve konsensüs.",
        "Candle-by-candle live signal stream and consensus across 7 models."
      ),
      accent: "text-info",
    },
    {
      href: "/news-correlation",
      icon: <Newspaper size={17} />,
      title: L("Haber Radarı", "News Radar"),
      desc: L(
        "Makro haberleri grafikteki fiyat hareketleriyle eşleştiren korelasyon.",
        "Correlation engine matching macro news directly to price moves."
      ),
      accent: "text-warn",
    },
  ];

  const categoryTabs: { key: SymbolCategoryKey; label: string }[] = [
    { key: "all", label: `${L("Tümü", "All")} (${registry.length})` },
    { key: "favorites", label: `★ ${L("Favoriler", "Favorites")}` },
    { key: "index", label: L("Endeksler", "Indices") },
    { key: "fx", label: L("Döviz (FX)", "Forex (FX)") },
    { key: "crypto", label: L("Kripto", "Crypto") },
    { key: "commodity", label: L("Emtia & Metal", "Metals & Energy") },
  ];

  const chartScene = viewMode === "chart";

  // On phones and tablets the chart scene owns the viewport: the page behind it must not scroll.
  useEffect(() => {
    document.documentElement.classList.toggle("chart-lock", chartScene);
    if (chartScene) window.scrollTo(0, 0);
    return () => document.documentElement.classList.remove("chart-lock");
  }, [chartScene]);

  return (
    <div
      className={`bg-canvas font-sans text-ink ${
        chartScene
          ? "flex h-[calc(100dvh-54px-env(safe-area-inset-top)-env(safe-area-inset-bottom))] flex-col overflow-hidden md:h-[calc(100dvh-env(safe-area-inset-top)-env(safe-area-inset-bottom))] lg:block lg:h-auto lg:min-h-screen lg:overflow-visible"
          : "min-h-screen"
      }`}
    >
      {/* Unified 2026 Liquid Glass Space Graphite Command Bar */}
      <NeuralNav viewMode={viewMode} onViewModeChange={setViewMode} />

      <AnimatePresence mode="wait">
        {viewMode === "chart" ? (
          <motion.div
            key="scene-chart"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            className="flex min-h-0 flex-1 flex-col"
          >
            {/* Desktop-only Pinned Favorites Ticker Strip (hidden on mobile so chart stays clutter-free!) */}
            <div className="hidden lg:block border-b border-white/[0.08] bg-panel">
              <div className="mx-auto flex max-w-[1680px] items-center justify-between gap-2 overflow-x-auto px-6 py-1.5 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
                <div className="flex items-center gap-1.5">
                  {stripSymbols.map((item, idx) => {
                    const q = quotes[item.symbol];
                    const isSelected = activeSymbol === item.symbol;
                    const accent = getAssetAccent(item.asset_class);
                    const neuralSlug = NEURAL_SLUGS[item.symbol];
                    return (
                      <div
                        key={item.symbol}
                        className={`flex shrink-0 items-center rounded-[8px] border transition-all duration-150 ${
                          isSelected
                            ? "border-[#F0B44C]/45 bg-gradient-to-b from-[#2A2F3D] to-[#1D212B] text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.2),0_2px_8px_rgba(0,0,0,0.35)]"
                            : "border-white/[0.08] bg-raised text-ink hover:border-white/[0.18]"
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => setActiveSymbol(item.symbol)}
                          title={`${item.full_name} (${L("Kısayol", "Shortcut")}: ${idx + 1})`}
                          className="flex items-center gap-1.5 px-3 py-1 text-left cursor-pointer"
                        >
                          <span
                            className="h-1.5 w-1.5 rounded-full shrink-0"
                            style={{ background: accent }}
                          />
                          <span className="text-[11px] font-semibold tracking-tight">
                            {item.label}
                          </span>
                          <span className="font-mono text-[11px] font-semibold tabular-nums">
                            {q && typeof q.price === "number" && q.price > 0
                              ? formatPrice(q.price, item.decimals)
                              : "—"}
                          </span>
                          {q && typeof q.change_pct === "number" && (
                            <span
                              className={`font-mono text-[10px] font-medium tabular-nums ${
                                q.change_pct >= 0
                                  ? isSelected
                                    ? "text-[#0B845E]"
                                    : "text-[#2DD4A0]"
                                  : isSelected
                                    ? "text-[#C93346]"
                                    : "text-[#F26470]"
                              }`}
                            >
                              {q.change_pct >= 0 ? "+" : "-"}
                              {Math.abs(q.change_pct).toFixed(2)}%
                            </span>
                          )}
                        </button>
                        {neuralSlug && (
                          <Link
                            href={`/neural/${neuralSlug}`}
                            title={L(`${item.full_name} Neural Paneli`, `Open ${item.full_name} Neural Panel`)}
                            className={`flex h-full items-center border-l px-2 py-1 transition ${
                              isSelected
                                ? "border-[#071022]/15 text-[#071022]/70 hover:text-[#071022]"
                                : "border-white/[0.08] text-ink-2 hover:text-white"
                            }`}
                          >
                            <ArrowUpRight size={12} />
                          </Link>
                        )}
                      </div>
                    );
                  })}
                </div>

                {/* Right utility: Fullscreen Studio & Smooth scroll to Modules */}
                <div className="flex shrink-0 items-center gap-2">
                  <button
                    type="button"
                    onClick={scrollToModules}
                    className="flex items-center gap-1 rounded-full border border-white/[0.1] bg-white/[0.04] px-3 py-1 text-[11px] font-medium text-ink-2 transition hover:border-white/[0.22] hover:text-white cursor-pointer"
                  >
                    <span>{L("Modüller", "Modules")}</span>
                    <ChevronDown size={12} />
                  </button>
                  <Link
                    href="/aether-studio"
                    title={L("Tam Ekran Aether Studio", "Full-Screen Aether Studio")}
                    className="flex items-center gap-1 rounded-full border border-white/[0.1] bg-white/[0.04] px-3 py-1 text-[11px] font-medium text-ink-2 transition hover:border-white/[0.22] hover:text-white"
                  >
                    <Maximize2 size={11} />
                    <span>{L("Tam Ekran", "Full Screen")}</span>
                  </Link>
                </div>
              </div>
            </div>

            {/* Primary Viewport: Edge-to-Edge Chart Workspace (Portrait & Landscape Safe!) */}
            <section
              aria-label={L("Canlı Ana Grafik Çalışma Alanı", "Live Main Chart Workspace")}
              className="min-h-0 w-full flex-1 lg:h-[calc(100vh-88px)] lg:max-h-[1120px] lg:min-h-[560px] lg:flex-none lg:border-b lg:border-white/[0.08]"
            >
              <AetherChartStudio
                embedded
                externalSymbol={activeSymbol}
                onSymbolChange={setActiveSymbol}
              />
            </section>

            {/* Apple Bento Module Dock */}
            <section
              ref={bentoRef}
              aria-label={L("Hızlı Erişim Modülleri", "Quick Access Modules")}
              className="mx-auto hidden w-full max-w-[1680px] px-4 py-8 md:px-6 lg:block"
            >
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <p className="font-mono text-[10.5px] font-medium uppercase tracking-[0.14em] text-ink-3">
                    {L("MODÜLLER & İSTİHBARAT", "MODULES & INTELLIGENCE")}
                  </p>
                  <h2 className="mt-0.5 text-[16px] font-semibold text-ink">
                    {L("Komuta Araçları", "Command Tools")}
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={() => setViewMode("command")}
                  className="flex items-center gap-1.5 rounded-lg border border-white/[0.08] bg-panel px-3 py-1.5 text-[11.5px] font-medium text-ink-2 transition hover:border-info/35 hover:text-ink cursor-pointer"
                >
                  <span>{L("Tüm Piyasalar & Komuta Merkezi", "All Markets & Command Center")}</span>
                  <ArrowRight size={12} />
                </button>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                {quickModules.map((qk) => (
                  <Link
                    key={qk.href}
                    href={qk.href}
                    className="group flex h-full items-start gap-3.5 rounded-2xl border border-white/[0.065] bg-panel p-4 transition-all duration-150 hover:border-info/30 hover:bg-raised"
                  >
                    <span
                      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-white/[0.07] bg-raised ${qk.accent}`}
                    >
                      {qk.icon}
                    </span>
                    <span className="min-w-0">
                      <span className="flex items-center gap-1 text-[13.5px] font-semibold text-ink">
                        <span>{qk.title}</span>
                        <ArrowUpRight
                          size={12}
                          className="text-ink-3 transition-transform duration-150 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-info"
                        />
                      </span>
                      <span className="mt-1 block text-[12px] leading-relaxed text-ink-2">
                        {qk.desc}
                      </span>
                    </span>
                  </Link>
                ))}
              </div>
            </section>
          </motion.div>
        ) : (
          /* Scene 2: Categorized 19-Instrument Command Center */
          <motion.main
            key="scene-command"
            initial={{ opacity: 0, scale: 0.988, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.988, y: -6 }}
            transition={{ duration: 0.24, ease: [0.22, 1, 0.36, 1] }}
            className="mx-auto max-w-[1360px] px-4 pb-16 md:px-8"
          >
            <div className="pb-7 pt-9 text-center md:pt-12">
              <p className="font-mono text-[10.5px] font-medium uppercase tracking-[0.28em] text-info">
                {L("Komuta Merkezi", "Command Center")}
              </p>
              <h1 className="mt-2 text-2xl font-medium tracking-tight text-ink md:text-3xl">
                {L("19 Küresel Enstrüman — ", "19 Global Instruments — ")}
                <span className="font-semibold text-white">ForexSAI Core</span>
              </h1>
              <p className="mt-2 text-xs text-ink-2">
                {L(
                  "Yıldız ile favorilerini üst şeride sabitle, 'Grafikte Aç' ile anında canlı Aether Studio'ya geç (Kısayol: G veya ⌘K).",
                  "Star favorites to pin to the top strip, or click 'Open Chart' to morph into live Aether Studio (Shortcut: G or ⌘K)."
                )}
              </p>

              {/* Category Filter Pills */}
              <div className="mt-5 flex flex-wrap items-center justify-center gap-1.5">
                {categoryTabs.map((c) => {
                  const active = cmdCategory === c.key;
                  return (
                    <button
                      key={c.key}
                      type="button"
                      onClick={() => setCmdCategory(c.key)}
                      className={`rounded-xl border px-3 py-1.5 text-[11.5px] font-medium transition cursor-pointer ${
                        active
                          ? "border-info/45 bg-info/15 text-ink"
                          : "border-white/[0.07] bg-panel text-ink-2 hover:border-white/[0.15] hover:text-ink"
                      }`}
                    >
                      {c.label}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Filtered Instrument Cards */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {commandSymbols.map((item, i) => (
                <CommandSymbolCard
                  key={item.symbol}
                  item={item}
                  q={quotes[item.symbol]}
                  i={i}
                  isActive={activeSymbol === item.symbol}
                  isFav={isFavorite(item.symbol)}
                  onToggleFav={toggleFavorite}
                  onOpenInChart={handleOpenInChart}
                />
              ))}
            </div>

            {/* 4 Quick Access Cards */}
            <div className="mt-9 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {quickModules.map((qk, i) => (
                <motion.div
                  key={qk.href + qk.title}
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.15 + i * 0.05, duration: 0.35 }}
                >
                  <Link
                    href={qk.href}
                    className="group flex h-full items-start gap-3.5 rounded-2xl border border-white/[0.065] bg-panel p-5 transition-all duration-150 hover:border-info/30 hover:bg-raised"
                  >
                    <span
                      className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-white/[0.07] bg-raised ${qk.accent}`}
                    >
                      {qk.icon}
                    </span>
                    <span>
                      <span className="block text-sm font-semibold text-ink">{qk.title}</span>
                      <span className="mt-1 block text-xs leading-relaxed text-ink-2">
                        {qk.desc}
                      </span>
                    </span>
                  </Link>
                </motion.div>
              ))}
            </div>

            <p className="mt-12 text-center font-mono text-[10px] tracking-[0.22em] text-ink-3">
              {L("7 MODEL · 19 ENSTRÜMAN · TEK ÇEKİRDEK", "7 MODELS · 19 INSTRUMENTS · ONE CORE")}
            </p>
          </motion.main>
        )}
      </AnimatePresence>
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
