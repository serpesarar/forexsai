"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  Bell,
  Camera,
  ChevronLeft,
  Columns2,
  Maximize2,
  Minimize2,
  Moon,
  Newspaper,
  PanelLeft,
  Save,
  Sparkles,
  Sun,
  Trash2,
  Zap,
} from "lucide-react";

import { fetcher } from "@/lib/api";
import { buildApiUrl } from "@/lib/api/base";
import { useI18nStore } from "@/lib/i18n/store";
import { AetherCanvas, type AetherCanvasHandle } from "./AetherCanvas";
import { NewsIntelSidebar } from "./NewsIntelSidebar";
import { SymbolPickerPopover, useFavoriteSymbols, type LiveQuoteEntry } from "./SymbolPickerPopover";
import {
  DEFAULT_SYMBOL_REGISTRY,
  exportAnalysisPngCard,
  formatPrice,
  formatTimestamp,
  hydrateChartModel,
  resolveSymbolDisplay,
} from "./chartMath";
import { AETHER_I18N, type AetherLang } from "./i18n";
import type {
  AetherBundleResponse,
  AetherTimeframe,
  AlertDraft,
  CanonicalSymbol,
  ChartType,
  LayerKey,
  LayerState,
  MarkerScreenCoord,
  NewsMarkerItem,
  SavedWorkspaceProfile,
  SplitMode,
  SymbolRegistryItem,
} from "./types";

const STORAGE_PREFS_KEY = "forexsai_aether_prefs_v1";
const STORAGE_PROFILES_KEY = "forexsai_aether_profiles_v1";

const DEFAULT_LAYERS: LayerState = {
  smc_ob: true,
  smc_struct: true,
  harmonic: true,
  sr_fakeout: true,
  fibo: false,
  channel: false,
  timemachine: true,
  profile_gex: true,
  confluence: true,
  signals_ema: false,
  news_pins: true,
};

const PRESETS: Record<"smc" | "harmonic" | "macro" | "full", { chartType?: ChartType; layers: LayerState }> = {
  smc: {
    chartType: "candles",
    layers: { ...DEFAULT_LAYERS, harmonic: false, fibo: false, channel: false, signals_ema: true },
  },
  harmonic: {
    chartType: "hollow",
    layers: { ...DEFAULT_LAYERS, smc_ob: false, smc_struct: false, fibo: true, channel: true, profile_gex: false },
  },
  macro: {
    chartType: "baseline",
    layers: { ...DEFAULT_LAYERS, smc_ob: false, smc_struct: false, harmonic: false, signals_ema: true },
  },
  full: {
    layers: {
      smc_ob: true,
      smc_struct: true,
      harmonic: true,
      sr_fakeout: true,
      fibo: true,
      channel: true,
      timemachine: true,
      profile_gex: true,
      confluence: true,
      signals_ema: true,
      news_pins: true,
    },
  },
};

const LAYER_META: { key: LayerKey; color: string }[] = [
  { key: "smc_ob", color: "#C49E58" },
  { key: "smc_struct", color: "#D69A3A" },
  { key: "harmonic", color: "#9E86F0" },
  { key: "sr_fakeout", color: "#CE7A5C" },
  { key: "fibo", color: "#648FFF" },
  { key: "channel", color: "#7B9BE0" },
  { key: "timemachine", color: "#58A6B8" },
  { key: "profile_gex", color: "#8B7AE8" },
  { key: "confluence", color: "#2CA872" },
  { key: "signals_ema", color: "#3BA97C" },
  { key: "news_pins", color: "#5E8BFF" },
];

const TIMEFRAMES: AetherTimeframe[] = ["5m", "15m", "30m", "1h", "4h", "1d"];
const CHART_TYPES: ChartType[] = ["candles", "heikin", "hollow", "area", "line", "bars", "baseline"];

export interface AetherChartStudioProps {
  embedded?: boolean;
  externalSymbol?: CanonicalSymbol;
  onSymbolChange?: (sym: CanonicalSymbol) => void;
}

export function AetherChartStudio({
  embedded = false,
  externalSymbol,
  onSymbolChange,
}: AetherChartStudioProps = {}) {
  const storeLocale = useI18nStore((s) => s.locale);
  const setStoreLocale = useI18nStore((s) => s.setLocale);
  const lang: AetherLang = storeLocale === "en" ? "en" : "tr";
  const dict = AETHER_I18N[lang];

  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [symbol, setSymbol] = useState<CanonicalSymbol>(externalSymbol ?? "NDX.INDX");
  const [timeframe, setTimeframe] = useState<AetherTimeframe>("1h");
  const [chartType, setChartType] = useState<ChartType>("candles");
  const [layers, setLayers] = useState<LayerState>(DEFAULT_LAYERS);
  const [activePreset, setActivePreset] = useState<string | null>(null);
  const [splitMode, setSplitMode] = useState<SplitMode>("single");

  const [savedProfiles, setSavedProfiles] = useState<SavedWorkspaceProfile[]>([]);
  const [profileNameInput, setProfileNameInput] = useState("");

  const [layersOpen, setLayersOpen] = useState(true);
  const [newsOpen, setNewsOpen] = useState(true);
  const [newsScope, setNewsScope] = useState<"relevant" | "all">("relevant");
  const [newsSubFilter, setNewsSubFilter] = useState<"all" | "matched" | "permanent" | "confirmed">("all");
  const [hoveredNewsId, setHoveredNewsId] = useState<string | null>(null);
  const [selectedNews, setSelectedNews] = useState<NewsMarkerItem | null>(null);
  const [liveInjectedNews, setLiveInjectedNews] = useState<NewsMarkerItem[]>([]);
  const [tetherPath, setTetherPath] = useState<{ x1: number; y1: number; x2: number; y2: number } | null>(null);
  const markerCoordsRef = useRef<{ coords: MarkerScreenCoord[]; rect: DOMRect } | null>(null);

  const [syncedTs, setSyncedTs] = useState<number | null>(null);

  const [alertMode, setAlertMode] = useState(false);
  const [alertDraft, setAlertDraft] = useState<AlertDraft | null>(null);
  const [aiAutopsyText, setAiAutopsyText] = useState<string | null>(null);
  const [aiAutopsyLoading, setAiAutopsyLoading] = useState(false);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const primaryCanvasRef = useRef<AetherCanvasHandle | null>(null);
  const isLight = theme === "light";
  const { favorites } = useFavoriteSymbols();

  const { data: batchQuotesPayload } = useQuery<{ quotes: Record<string, LiveQuoteEntry> } | null>({
    queryKey: ["aether-batch-quotes"],
    queryFn: async () => {
      try {
        return await fetcher<{ quotes: Record<string, LiveQuoteEntry> }>("/api/aether/quotes");
      } catch {
        return null;
      }
    },
    staleTime: 20_000,
    refetchInterval: 30_000,
  });
  const liveQuotes = batchQuotesPayload?.quotes ?? {};

  const showToast = useCallback((msg: string) => {
    setToastMsg(msg);
    setTimeout(() => setToastMsg((prev) => (prev === msg ? null : prev)), 3600);
  }, []);

  useEffect(() => {
    if (externalSymbol && externalSymbol !== symbol) {
      setSymbol(externalSymbol);
      setSelectedNews(null);
      setAiAutopsyText(null);
    }
  }, [externalSymbol]);

  useEffect(() => {
    try {
      if (typeof window !== "undefined" && window.innerWidth < 1024) {
        setLayersOpen(false);
        setNewsOpen(false);
      }
      const rawPrefs = localStorage.getItem(STORAGE_PREFS_KEY);
      if (rawPrefs) {
        const parsed = JSON.parse(rawPrefs);
        if (parsed.theme === "dark" || parsed.theme === "light") setTheme(parsed.theme);
        if (!externalSymbol && parsed.symbol) setSymbol(parsed.symbol);
        if (parsed.timeframe && TIMEFRAMES.includes(parsed.timeframe)) setTimeframe(parsed.timeframe);
        if (parsed.chartType && CHART_TYPES.includes(parsed.chartType)) setChartType(parsed.chartType);
        if (parsed.layers) setLayers((prev) => ({ ...prev, ...parsed.layers }));
      }
      const rawProfiles = localStorage.getItem(STORAGE_PROFILES_KEY);
      if (rawProfiles) setSavedProfiles(JSON.parse(rawProfiles));
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_PREFS_KEY, JSON.stringify({ theme, symbol, timeframe, chartType, layers }));
    } catch {
      // ignore
    }
  }, [theme, symbol, timeframe, chartType, layers]);

  // Dynamic Symbol Registry fetched live from backend (plug-and-play for any newly added symbol!)
  const { data: symbolsPayload } = useQuery<{ symbols: SymbolRegistryItem[] } | null>({
    queryKey: ["aether-symbols"],
    queryFn: async () => {
      try {
        return await fetcher<{ symbols: SymbolRegistryItem[] }>("/api/aether/symbols");
      } catch {
        return null;
      }
    },
    staleTime: 300_000,
  });
  const registry = useMemo(() => {
    const bySym = new Map<string, SymbolRegistryItem>();
    for (const item of DEFAULT_SYMBOL_REGISTRY) bySym.set(item.symbol.toUpperCase(), item);
    if (symbolsPayload?.symbols?.length) {
      for (const item of symbolsPayload.symbols) {
        if (item?.symbol) bySym.set(item.symbol.toUpperCase(), item);
      }
    }
    return Array.from(bySym.values());
  }, [symbolsPayload]);

  const { data: primaryBundle } = useQuery<AetherBundleResponse | null>({
    queryKey: ["aether-bundle", symbol, timeframe],
    queryFn: async () => {
      try {
        return await fetcher<AetherBundleResponse>(
          `/api/aether/bundle/${encodeURIComponent(symbol)}?timeframe=${timeframe}&limit=200`
        );
      } catch {
        return null;
      }
    },
    refetchInterval: 45_000,
    staleTime: 20_000,
  });

  const secondarySymbol: CanonicalSymbol =
    splitMode === "cross" ? (symbol === "XAUUSD" ? "NDX.INDX" : "XAUUSD") : symbol;
  const secondaryTf: AetherTimeframe =
    splitMode === "mtf" ? (timeframe === "5m" ? "1h" : "5m") : timeframe;

  const { data: secondaryBundle } = useQuery<AetherBundleResponse | null>({
    queryKey: ["aether-bundle", secondarySymbol, secondaryTf],
    enabled: splitMode !== "single",
    queryFn: async () => {
      try {
        return await fetcher<AetherBundleResponse>(
          `/api/aether/bundle/${encodeURIComponent(secondarySymbol)}?timeframe=${secondaryTf}&limit=200`
        );
      } catch {
        return null;
      }
    },
    refetchInterval: 45_000,
    staleTime: 20_000,
  });

  const primaryModel = useMemo(() => {
    const base = hydrateChartModel(symbol, timeframe, primaryBundle ?? null, registry);
    if (!liveInjectedNews.length) return base;
    const mergedNews = [...liveInjectedNews, ...base.newsItems];
    const matched = mergedNews.filter((n) => n.affects_current && n.candle_index !== null);
    return { ...base, newsItems: mergedNews, matchedNews: matched };
  }, [symbol, timeframe, primaryBundle, liveInjectedNews, registry]);

  const secondaryModel = useMemo(
    () =>
      splitMode !== "single"
        ? hydrateChartModel(secondarySymbol, secondaryTf, secondaryBundle ?? null, registry)
        : null,
    [splitMode, secondarySymbol, secondaryTf, secondaryBundle, registry]
  );

  const candlesLenRef = useRef(primaryModel.candles.length);
  candlesLenRef.current = primaryModel.candles.length;

  // Live SSE subscription to 5-minute News Impact Verifier
  useEffect(() => {
    let es: EventSource | null = null;
    try {
      es = new EventSource(buildApiUrl("/api/aether/impact-stream"));
      const handleEvent = (ev: MessageEvent) => {
        try {
          const data = JSON.parse(ev.data);
          if (!data || !data.id || data.status === "dismissed") return;
          const affects = data.symbol === symbol;
          const mapped: NewsMarkerItem = {
            id: data.id,
            headline_tr: data.headline_tr || data.headline_en,
            headline_en: data.headline_en || data.headline_tr,
            source: data.source || "Newsfeed SSE",
            latency_s: data.latency_s ?? 0.5,
            timestamp_ms: data.timestamp_ms ?? Date.now(),
            symbols: data.symbols || [data.symbol],
            affects_current: affects,
            candle_index: affects ? Math.max(0, candlesLenRef.current - 1) : null,
            status: data.status,
            direction: data.direction || "neutral",
            move_pct: Number(data.move_pct || 0),
            threshold_pct: Number(data.threshold_pct || resolveSymbolDisplay(symbol, registry).threshold_pct),
            score: Number(data.score || 85),
            reasoning_tr: data.reasoning_tr || "",
            reasoning_en: data.reasoning_en || "",
          };
          setLiveInjectedNews((prev) => {
            const idx = prev.findIndex((p) => p.id === mapped.id);
            if (idx >= 0) {
              const copy = [...prev];
              copy[idx] = mapped;
              return copy;
            }
            return [mapped, ...prev].slice(0, 20);
          });
          setSelectedNews((prev) => (prev && prev.id === mapped.id ? mapped : prev));
        } catch {
          // ignore
        }
      };
      es.addEventListener("marker_created", handleEvent);
      es.addEventListener("marker_verified", handleEvent);
    } catch {
      // optional when offline
    }
    return () => {
      es?.close();
    };
  }, [symbol, registry]);

  const recomputeTether = useCallback(() => {
    const targetId = hoveredNewsId || selectedNews?.id;
    if (!targetId || !newsOpen || !layers.news_pins || !markerCoordsRef.current) {
      setTetherPath(null);
      return;
    }
    const hb = markerCoordsRef.current.coords.find((m) => m.id === targetId);
    const cardEl = document.getElementById(`aether-news-card-${targetId}`);
    if (!hb || !cardEl) {
      setTetherPath(null);
      return;
    }
    const cardRect = cardEl.getBoundingClientRect();
    const canvasRect = markerCoordsRef.current.rect;
    if (cardRect.bottom < 70 || cardRect.top > window.innerHeight - 20) {
      setTetherPath(null);
      return;
    }
    setTetherPath({
      x1: cardRect.left,
      y1: cardRect.top + Math.min(28, cardRect.height / 2),
      x2: canvasRect.left + hb.x,
      y2: canvasRect.top + hb.y,
    });
  }, [hoveredNewsId, selectedNews, newsOpen, layers.news_pins]);

  useEffect(() => {
    recomputeTether();
  }, [recomputeTether]);

  const isFocusMode = !layersOpen && !newsOpen;
  const toggleFocusMode = useCallback(() => {
    if (!layersOpen && !newsOpen) {
      setLayersOpen(true);
      setNewsOpen(true);
    } else {
      setLayersOpen(false);
      setNewsOpen(false);
    }
  }, [layersOpen, newsOpen]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
      if (e.key >= "1" && e.key <= "7") {
        setChartType(CHART_TYPES[Number(e.key) - 1]);
      } else if (e.key.toLowerCase() === "r") {
        primaryCanvasRef.current?.resetView();
      } else if (e.key.toLowerCase() === "f") {
        toggleFocusMode();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggleFocusMode]);

  const handleFocusNews = useCallback((item: NewsMarkerItem) => {
    setSelectedNews(item);
    setAiAutopsyText(null);
    if (item.candle_index !== null) {
      setLayers((prev) => (prev.news_pins ? prev : { ...prev, news_pins: true }));
      primaryCanvasRef.current?.focusCandleIndex(item.candle_index);
    }
    setTimeout(() => {
      const el = document.getElementById(`aether-news-card-${item.id}`);
      el?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }, 30);
  }, []);

  const handleTrigger5mTest = async () => {
    const cfg = resolveSymbolDisplay(symbol, registry, primaryBundle?.profile);
    const simMove = +(cfg.threshold_pct * 2.1).toFixed(2);
    try {
      await fetcher("/api/aether/verify-event", {
        method: "POST",
        body: JSON.stringify({
          symbol,
          headline_en: `BREAKING: Institutional liquidity impulse detected on ${cfg.label}`,
          headline_tr: `SON DAKİKA: ${cfg.label} üzerinde kurumsal likidite akışı tespit edildi`,
          source: "Newsfeed SSE",
          score: 91,
          direction: "up",
          verify_delay_s: 3,
          simulated_move_pct: simMove,
        }),
      });
      showToast(dict.simStarted);
    } catch {
      const id = `sim_local_${Date.now()}`;
      const lastIdx = Math.max(0, primaryModel.candles.length - 1);
      const pendingItem: NewsMarkerItem = {
        id,
        headline_tr: `SON DAKİKA: ${cfg.label} için 5dk doğrulama testi başlatıldı`,
        headline_en: `BREAKING: 5m verification test started for ${cfg.label}`,
        source: "Newsfeed SSE",
        latency_s: 0.4,
        timestamp_ms: Date.now(),
        symbols: [symbol],
        affects_current: true,
        candle_index: lastIdx,
        status: "pending",
        direction: "up",
        move_pct: 0.05,
        threshold_pct: cfg.threshold_pct,
        score: 86,
        reasoning_tr: `5dk etki doğrulama penceresi açık (${cfg.label} eşiği %${cfg.threshold_pct.toFixed(2)}).`,
        reasoning_en: `5m verification window active (${cfg.label} threshold ${cfg.threshold_pct.toFixed(2)}%).`,
      };
      setLiveInjectedNews((prev) => [pendingItem, ...prev]);
      handleFocusNews(pendingItem);
      showToast(dict.simStarted);
      setTimeout(() => {
        const confirmedItem: NewsMarkerItem = {
          ...pendingItem,
          status: "confirmed",
          move_pct: simMove,
          score: 94,
          reasoning_tr: `5dk doğrulama BAŞARILI: +${simMove}% hareket eşiği aştı ve muma kilitlendi.`,
          reasoning_en: `5m verification PASSED: +${simMove}% move exceeded threshold and locked to candle.`,
        };
        setLiveInjectedNews((prev) => prev.map((x) => (x.id === id ? confirmedItem : x)));
        setSelectedNews((prev) => (prev && prev.id === id ? confirmedItem : prev));
      }, 2200);
    }
  };

  const handleAskDeepSeek = async () => {
    if (!selectedNews || selectedNews.candle_index === null) return;
    const candle = primaryModel.candles[selectedNews.candle_index];
    if (!candle) return;
    setAiAutopsyLoading(true);
    try {
      const res = await fetcher<{ explanation: string }>("/api/aether/explain-candle", {
        method: "POST",
        body: JSON.stringify({
          symbol,
          timeframe,
          timestamp_ms: candle.timestamp,
          open: candle.open,
          high: candle.high,
          low: candle.low,
          close: candle.close,
          lang,
          headline: lang === "tr" ? selectedNews.headline_tr : selectedNews.headline_en,
        }),
      });
      setAiAutopsyText(res.explanation);
    } catch {
      setAiAutopsyText(lang === "tr" ? selectedNews.reasoning_tr : selectedNews.reasoning_en);
    } finally {
      setAiAutopsyLoading(false);
    }
  };

  const handleSaveProfile = () => {
    const trimmed = profileNameInput.trim();
    if (!trimmed) return;
    const next: SavedWorkspaceProfile = {
      id: `prof_${Date.now()}`,
      name: trimmed,
      chartType,
      layers: { ...layers },
    };
    const updated = [next, ...savedProfiles].slice(0, 8);
    setSavedProfiles(updated);
    setProfileNameInput("");
    try {
      localStorage.setItem(STORAGE_PROFILES_KEY, JSON.stringify(updated));
    } catch {
      // ignore
    }
    showToast(`${dict.profileSaved} (${trimmed})`);
  };

  const handleDeleteProfile = (id: string) => {
    const updated = savedProfiles.filter((p) => p.id !== id);
    setSavedProfiles(updated);
    try {
      localStorage.setItem(STORAGE_PROFILES_KEY, JSON.stringify(updated));
    } catch {
      // ignore
    }
  };

  const handleCreateAlert = async () => {
    if (!alertDraft) return;
    try {
      await fetcher("/api/alerts", {
        method: "POST",
        body: JSON.stringify({
          symbol: alertDraft.symbol,
          kind: alertDraft.kind,
          price: alertDraft.price,
          label: alertDraft.label || `${alertDraft.symbol} @ ${alertDraft.price}`,
          one_shot: true,
          notify_telegram: true,
        }),
      });
      showToast(dict.alertCreatedOk);
    } catch {
      showToast(dict.alertAuthWarn);
    } finally {
      setAlertDraft(null);
      setAlertMode(false);
    }
  };

  const handleExportPng = () => {
    const cv = primaryCanvasRef.current?.getCanvas();
    if (!cv) return;
    const last = primaryModel.candles[primaryModel.candles.length - 1];
    exportAnalysisPngCard(cv, {
      symbol,
      timeframe,
      chartType: dict.chartTypes[chartType].short,
      price: formatPrice(last?.close ?? 0, primaryModel.decimals),
      layersCount: Object.values(layers).filter(Boolean).length,
    });
    showToast(dict.exportSuccess);
  };

  const lastBar = primaryModel.candles[primaryModel.candles.length - 1];
  const prevBar = primaryModel.candles[Math.max(0, primaryModel.candles.length - 15)];
  const priceChangePct =
    lastBar?.close != null && prevBar?.close
      ? ((lastBar.close - prevBar.close) / prevBar.close) * 100
      : 0;
  const activeLayerCount = Object.values(layers).filter(Boolean).length;

  // Exact Space Black Matte & Paper Matte Control Tokens
  const segTrack = isLight
    ? "bg-[#EAEAEF] border border-black/[0.04]"
    : "bg-[#101013] border border-white/[0.05]";
  const segActive = isLight
    ? "bg-white text-[#1D1D1F] shadow-[0_1px_2px_rgba(0,0,0,0.08)]"
    : "bg-[#26262B] text-[#F2F2F5] shadow-[0_1px_2px_rgba(0,0,0,0.45),inset_0_1px_0_rgba(255,255,255,0.06)]";
  const segIdle = isLight
    ? "text-[#6E6E73] hover:text-[#1D1D1F]"
    : "text-[#9898A0] hover:text-[#F2F2F5]";
  const iconBtn = isLight
    ? "bg-[#F2F2F7] hover:bg-[#E6E6EC] border border-black/[0.06] text-[#1D1D1F]"
    : "bg-[#1F1F24] hover:bg-[#27272D] border border-white/[0.065] text-[#D1D1D6] hover:text-[#F2F2F5]";
  const iconBtnActive = isLight
    ? "bg-[#1D1D1F] border border-[#1D1D1F] text-white"
    : "bg-[#2C2C33] border border-white/[0.15] text-[#F2F2F5] shadow-[inset_0_1px_0_rgba(255,255,255,0.07)]";

  return (
    <div
      style={{
        fontFamily: "-apple-system, BlinkMacSystemFont, 'SF Pro Display', 'SF Pro Text', Inter, sans-serif",
      }}
      className={`relative flex flex-col ${
        embedded ? "h-full w-full" : "h-screen w-screen"
      } overflow-hidden transition-colors ${
        isLight ? "bg-[#F5F5F7] text-[#1D1D1F]" : "bg-[#111113] text-[#F2F2F5]"
      }`}
    >
      {/* Subtle Hairline Architectural Tether */}
      {tetherPath && (
        <svg className="fixed inset-0 w-full h-full pointer-events-none z-50">
          <path
            d={`M ${tetherPath.x1} ${tetherPath.y1} C ${tetherPath.x1 - 72} ${tetherPath.y1}, ${tetherPath.x2 + 72} ${tetherPath.y2}, ${tetherPath.x2} ${tetherPath.y2}`}
            fill="none"
            stroke={isLight ? "rgba(58,111,247,0.6)" : "rgba(100,143,255,0.6)"}
            strokeWidth="1.5"
            strokeDasharray="4 4"
          />
          <circle cx={tetherPath.x1} cy={tetherPath.y1} r="3.2" fill={isLight ? "#3A6FF7" : "#648FFF"} />
          <circle
            cx={tetherPath.x2}
            cy={tetherPath.y2}
            r="4.5"
            fill="none"
            stroke={isLight ? "#3A6FF7" : "#648FFF"}
            strokeWidth="1.5"
          />
        </svg>
      )}

      {/* Space Black Matte Floating Toast */}
      {toastMsg && (
        <div
          className={`fixed bottom-7 right-7 z-50 px-3.5 py-2 rounded-[10px] text-[12px] font-medium backdrop-blur-xl border shadow-2xl ${
            isLight
              ? "bg-white/95 border-black/[0.08] text-[#1D1D1F]"
              : "bg-[#222227]/95 border-white/[0.11] text-[#F2F2F5]"
          }`}
        >
          {toastMsg}
        </div>
      )}

      {/* ══════════════════════════════════════════════════════════════════ */}
      {/* SPACE BLACK MATTE TOP COMMAND BAR                                  */}
      {/* ══════════════════════════════════════════════════════════════════ */}
      <header
        className={`h-[52px] shrink-0 px-3.5 flex items-center justify-between gap-3 border-b overflow-x-auto ${
          isLight
            ? "bg-[#FAFAFC] border-black/[0.07]"
            : "bg-[#17171A] border-white/[0.065]"
        }`}
      >
        {/* Left: Back + Dock Toggle + Symbol Segmented Control + Live KPI */}
        <div className="flex items-center gap-2.5 shrink-0">
          {!embedded && (
            <Link
              href="/"
              className={`h-7 px-2.5 rounded-[7px] text-[11.5px] font-medium flex items-center gap-1 transition ${iconBtn}`}
            >
              <ChevronLeft className="w-3.5 h-3.5" />
              <span>{dict.backDashboard}</span>
            </Link>
          )}

          <button
            onClick={() => setLayersOpen((v) => !v)}
            title={dict.toggleLayers}
            className={`h-7 w-7 rounded-[7px] flex items-center justify-center transition cursor-pointer ${
              layersOpen ? iconBtnActive : iconBtn
            }`}
          >
            <PanelLeft className="w-3.5 h-3.5" />
          </button>

          <div className="flex items-center gap-1.5">
            <div className={`flex items-center gap-0.5 p-[3px] rounded-[9px] ${segTrack}`}>
              {(() => {
                const pinned = registry.filter((item) => favorites.includes(item.symbol)).slice(0, 4);
                const hasActive = pinned.some((item) => item.symbol === symbol);
                const activeItem = registry.find((item) => item.symbol === symbol);
                const quickItems = hasActive || !activeItem ? pinned : [...pinned.slice(0, 3), activeItem];
                return quickItems.map((item) => (
                  <button
                    key={item.symbol}
                    onClick={() => {
                      setSymbol(item.symbol);
                      onSymbolChange?.(item.symbol);
                      setSelectedNews(null);
                      setAiAutopsyText(null);
                    }}
                    className={`px-2.5 py-1 rounded-[6.5px] text-[11.5px] font-medium tracking-tight transition-all cursor-pointer ${
                      symbol === item.symbol ? segActive : segIdle
                    }`}
                  >
                    {item.label}
                  </button>
                ));
              })()}
            </div>

            <SymbolPickerPopover
              registry={registry}
              activeSymbol={symbol}
              onSelect={(sym) => {
                setSymbol(sym);
                onSymbolChange?.(sym);
                setSelectedNews(null);
                setAiAutopsyText(null);
              }}
              quotes={liveQuotes}
              lang={lang}
              isLight={isLight}
              compactTrigger
              enableShortcut={!embedded}
            />
          </div>

          <div className="flex items-baseline gap-2 pl-1">
            <span className="text-[17px] font-semibold font-mono tracking-tight tabular-nums">
              {formatPrice(lastBar?.close ?? 0, primaryModel.decimals)}
            </span>
            <span
              className={`px-1.5 py-0.5 rounded-[5px] text-[11px] font-semibold font-mono tabular-nums ${
                priceChangePct >= 0
                  ? isLight
                    ? "bg-[#1E8E5A]/10 text-[#1E8E5A]"
                    : "bg-[#2CA872]/12 text-[#2CA872]"
                  : isLight
                  ? "bg-[#C93844]/10 text-[#C93844]"
                  : "bg-[#D94B57]/12 text-[#D94B57]"
              }`}
            >
              {priceChangePct >= 0 ? "▲ +" : "▼ "}
              {priceChangePct.toFixed(2)}%
            </span>
          </div>
        </div>

        {/* Center: Timeframes + 7 Chart Types */}
        <div className="flex items-center gap-2 shrink-0">
          <div className={`flex items-center gap-0.5 p-[3px] rounded-[9px] ${segTrack}`}>
            {TIMEFRAMES.map((tf) => (
              <button
                key={tf}
                onClick={() => {
                  setTimeframe(tf);
                  setSelectedNews(null);
                  setAiAutopsyText(null);
                }}
                className={`px-2 py-1 rounded-[6.5px] text-[11px] font-medium uppercase transition-all cursor-pointer ${
                  timeframe === tf ? segActive : segIdle
                }`}
              >
                {tf}
              </button>
            ))}
          </div>

          <div className={`flex items-center gap-0.5 p-[3px] rounded-[9px] ${segTrack}`}>
            {CHART_TYPES.map((ct) => (
              <button
                key={ct}
                onClick={() => setChartType(ct)}
                className={`px-2 py-1 rounded-[6.5px] text-[11px] font-medium transition-all cursor-pointer ${
                  chartType === ct ? segActive : segIdle
                }`}
              >
                {dict.chartTypes[ct].short}
              </button>
            ))}
          </div>
        </div>

        {/* Right: Clean Space Black Matte Action Cluster */}
        <div className="flex items-center gap-1.5 shrink-0">
          <button
            onClick={() =>
              setSplitMode((m) => (m === "single" ? "mtf" : m === "mtf" ? "cross" : "single"))
            }
            className={`h-7 px-2.5 rounded-[7px] text-[11px] font-medium flex items-center gap-1.5 transition cursor-pointer ${
              splitMode !== "single" ? iconBtnActive : iconBtn
            }`}
          >
            <Columns2 className="w-3.5 h-3.5" />
            <span>
              {splitMode === "single"
                ? dict.splitSingle
                : splitMode === "mtf"
                ? dict.splitMtf
                : dict.splitCross}
            </span>
          </button>

          <button
            onClick={() => setAlertMode((v) => !v)}
            title={dict.alertMode}
            className={`h-7 px-2.5 rounded-[7px] text-[11px] font-medium flex items-center gap-1.5 transition cursor-pointer ${
              alertMode
                ? isLight
                  ? "bg-[#B87A14]/12 border border-[#B87A14]/35 text-[#B87A14]"
                  : "bg-[#D69A3A]/15 border border-[#D69A3A]/40 text-[#D69A3A]"
                : iconBtn
            }`}
          >
            <Bell className="w-3.5 h-3.5" />
            <span className="hidden 2xl:inline">{dict.alertMode}</span>
          </button>

          <button
            onClick={handleExportPng}
            title={dict.exportPng}
            className={`h-7 w-7 rounded-[7px] flex items-center justify-center transition cursor-pointer ${iconBtn}`}
          >
            <Camera className="w-3.5 h-3.5" />
          </button>

          <button
            onClick={handleTrigger5mTest}
            title={dict.simBreaking}
            className={`h-7 px-2.5 rounded-[7px] text-[11px] font-medium flex items-center gap-1 transition cursor-pointer ${iconBtn}`}
          >
            <Zap className={`w-3.5 h-3.5 ${isLight ? "text-[#3A6FF7]" : "text-[#648FFF]"}`} />
            <span className="hidden xl:inline">{dict.simBreaking}</span>
          </button>

          <button
            onClick={toggleFocusMode}
            title={isFocusMode ? dict.exitFocusMode : dict.focusMode}
            className={`h-7 px-2.5 rounded-[7px] text-[11px] font-medium flex items-center gap-1 transition cursor-pointer ${
              isFocusMode ? iconBtnActive : iconBtn
            }`}
          >
            {isFocusMode ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
            <span>{isFocusMode ? dict.exitFocusMode : `${dict.focusMode} (F)`}</span>
          </button>

          <button
            onClick={() => setNewsOpen((v) => !v)}
            title={dict.newsBtn}
            className={`h-7 px-2 rounded-[7px] text-[11px] font-medium flex items-center gap-1 transition cursor-pointer ${
              newsOpen ? iconBtnActive : iconBtn
            }`}
          >
            <Newspaper className="w-3.5 h-3.5" />
          </button>

          <button
            onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
            title={isLight ? dict.themeMatteDark : dict.themeMatteLight}
            className={`h-7 w-7 rounded-[7px] flex items-center justify-center transition cursor-pointer ${iconBtn}`}
          >
            {theme === "dark" ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
          </button>

          {!embedded && (
            <button
              onClick={() => setStoreLocale(lang === "tr" ? "en" : "tr")}
              className={`h-7 px-2 rounded-[7px] text-[11px] font-semibold tracking-wide transition cursor-pointer ${iconBtn}`}
            >
              {lang.toUpperCase()}
            </button>
          )}
        </div>
      </header>

      {/* ══════════════════════════════════════════════════════════════════ */}
      {/* MAIN STUDIO WORKSPACE                                              */}
      {/* ══════════════════════════════════════════════════════════════════ */}
      <div className="flex-1 flex min-h-0 overflow-hidden">
        {/* LEFT SPACE BLACK MATTE LAYER DOCK */}
        {layersOpen && (
          <aside
            className={`w-[248px] shrink-0 flex flex-col min-h-0 overflow-hidden border-r transition-colors ${
              isLight
                ? "bg-[#FAFAFC] border-black/[0.07]"
                : "bg-[#17171A] border-white/[0.065]"
            }`}
          >
            {/* Presets */}
            <div
              className={`p-3.5 border-b ${
                isLight ? "border-black/[0.06]" : "border-white/[0.06]"
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <span
                  className={`text-[10.5px] uppercase tracking-[0.08em] font-semibold ${
                    isLight ? "text-[#6E6E73]" : "text-[#9898A0]"
                  }`}
                >
                  {dict.presetsTitle}
                </span>
                <button
                  onClick={() => {
                    const empty = Object.keys(layers).reduce(
                      (acc, k) => ({ ...acc, [k]: false }),
                      {} as LayerState
                    );
                    setLayers(empty);
                    setActivePreset(null);
                  }}
                  className="text-[11px] font-medium text-[#86868B] hover:text-current transition cursor-pointer"
                >
                  {dict.cleanAll}
                </button>
              </div>
              <div className={`grid grid-cols-2 gap-1 p-[3px] rounded-[9px] ${segTrack}`}>
                {(["smc", "harmonic", "macro", "full"] as const).map((pk) => {
                  const isSel = activePreset === pk;
                  return (
                    <button
                      key={pk}
                      onClick={() => {
                        setActivePreset(pk);
                        setLayers(PRESETS[pk].layers);
                        if (PRESETS[pk].chartType) setChartType(PRESETS[pk].chartType!);
                      }}
                      className={`px-2.5 py-1.5 rounded-[7px] text-[11px] font-medium text-left transition-all cursor-pointer ${
                        isSel ? segActive : segIdle
                      }`}
                    >
                      {dict.presets[pk]}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Matte Layer List */}
            <div className="flex-1 overflow-y-auto p-3 space-y-1">
              <div className="flex items-center justify-between px-1 pb-1.5">
                <span
                  className={`text-[10.5px] uppercase tracking-[0.08em] font-semibold ${
                    isLight ? "text-[#6E6E73]" : "text-[#9898A0]"
                  }`}
                >
                  {dict.layersTitle}
                </span>
                <span className="text-[11px] font-mono tabular-nums text-[#86868B]">
                  {activeLayerCount}/{LAYER_META.length}
                </span>
              </div>

              {LAYER_META.map((item) => {
                const on = layers[item.key];
                const txt = dict.layers[item.key];
                return (
                  <button
                    key={item.key}
                    onClick={() => {
                      setLayers((prev) => ({ ...prev, [item.key]: !prev[item.key] }));
                      setActivePreset(null);
                    }}
                    className={`w-full text-left px-2.5 py-2 rounded-[9px] flex items-center justify-between gap-2.5 transition cursor-pointer border ${
                      on
                        ? isLight
                          ? "bg-white border-black/[0.08] shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
                          : "bg-[#212126] border-white/[0.09]"
                        : isLight
                        ? "bg-transparent border-transparent hover:bg-black/[0.03]"
                        : "bg-transparent border-transparent hover:bg-white/[0.03]"
                    }`}
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span
                        className="w-2 h-2 rounded-full shrink-0 transition-opacity"
                        style={{
                          backgroundColor: on
                            ? item.color
                            : isLight
                            ? "rgba(29,29,31,0.18)"
                            : "rgba(255,255,255,0.18)",
                        }}
                      />
                      <div className="min-w-0">
                        <div
                          className={`text-[11.5px] font-medium truncate ${
                            on
                              ? isLight
                                ? "text-[#1D1D1F]"
                                : "text-[#F2F2F5]"
                              : isLight
                              ? "text-[#6E6E73]"
                              : "text-[#9898A0]"
                          }`}
                        >
                          {txt.name}
                        </div>
                        <div className="text-[10px] truncate text-[#86868B] opacity-80">
                          {txt.sub}
                        </div>
                      </div>
                    </div>

                    {/* Matte Sage iOS/macOS Switch */}
                    <div
                      className={`w-7 h-4 rounded-full p-[2px] shrink-0 transition-colors ${
                        on
                          ? isLight
                            ? "bg-[#1E8E5A]"
                            : "bg-[#2CA872]"
                          : isLight
                          ? "bg-black/[0.12]"
                          : "bg-white/[0.12]"
                      }`}
                    >
                      <div
                        className={`w-3 h-3 rounded-full bg-white shadow-sm transition-transform ${
                          on ? "translate-x-3" : "translate-x-0"
                        }`}
                      />
                    </div>
                  </button>
                );
              })}

              {/* Saved Profiles */}
              <div
                className={`pt-3 mt-3 px-1 border-t space-y-2 ${
                  isLight ? "border-black/[0.06]" : "border-white/[0.06]"
                }`}
              >
                <div
                  className={`text-[10.5px] uppercase tracking-[0.08em] font-semibold ${
                    isLight ? "text-[#6E6E73]" : "text-[#9898A0]"
                  }`}
                >
                  {dict.savedLayoutsTitle}
                </div>
                <div className="flex items-center gap-1.5">
                  <input
                    value={profileNameInput}
                    onChange={(e) => setProfileNameInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") handleSaveProfile();
                    }}
                    placeholder={dict.saveLayoutPlaceholder}
                    className={`flex-1 min-w-0 px-2.5 py-1.5 rounded-[7px] text-[11px] border focus:outline-none ${
                      isLight
                        ? "bg-white border-black/[0.09] text-[#1D1D1F] placeholder:text-[#86868B]"
                        : "bg-[#121215] border-white/[0.08] text-[#F2F2F5] placeholder:text-[#63636B]"
                    }`}
                  />
                  <button
                    onClick={handleSaveProfile}
                    disabled={!profileNameInput.trim()}
                    title={dict.saveBtn}
                    className={`h-7 w-7 rounded-[7px] flex items-center justify-center shrink-0 transition cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed ${iconBtn}`}
                  >
                    <Save className="w-3.5 h-3.5" />
                  </button>
                </div>
                {savedProfiles.length > 0 && (
                  <div className="space-y-1">
                    {savedProfiles.map((prof) => (
                      <div
                        key={prof.id}
                        className={`flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-[7px] border text-[11px] ${
                          isLight ? "bg-white border-black/[0.06]" : "bg-[#1C1C20] border-white/[0.06]"
                        }`}
                      >
                        <button
                          onClick={() => {
                            setChartType(prof.chartType);
                            setLayers(prof.layers);
                            setActivePreset(null);
                            showToast(`${dict.profileLoaded} (${prof.name})`);
                          }}
                          className="truncate text-left font-medium hover:opacity-75 cursor-pointer"
                        >
                          {prof.name}
                        </button>
                        <button
                          onClick={() => handleDeleteProfile(prof.id)}
                          className="text-[#86868B] hover:text-[#D94B57] cursor-pointer"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Adaptive Engine Footnote */}
            <div
              className={`p-3 border-t ${
                isLight ? "bg-[#F2F2F6] border-black/[0.06]" : "bg-[#131316] border-white/[0.06]"
              }`}
            >
              <div className="text-[10px] uppercase tracking-[0.08em] font-semibold opacity-80 mb-1">
                {dict.adaptiveTitle}
              </div>
              <p className={`text-[11px] leading-[1.45] ${isLight ? "text-[#6E6E73]" : "text-[#9898A0]"}`}>
                {dict.chartTypes[chartType].desc}
              </p>
            </div>
          </aside>
        )}

        {/* CENTER CHART STAGE */}
        <section className="flex-1 flex flex-col min-w-0 relative overflow-hidden">
          <div
            className={`flex-1 min-h-0 grid ${
              splitMode === "single"
                ? "grid-cols-1"
                : `grid-cols-1 lg:grid-cols-2 divide-x ${
                    isLight ? "divide-black/[0.08]" : "divide-white/[0.08]"
                  }`
            }`}
          >
            <div className="relative min-h-0 min-w-0">
              <AetherCanvas
                ref={primaryCanvasRef}
                model={primaryModel}
                chartType={chartType}
                layers={layers}
                lang={lang}
                theme={theme}
                alertMode={alertMode}
                hoveredNewsId={hoveredNewsId}
                selectedNewsId={selectedNews?.id ?? null}
                syncedTimestamp={syncedTs}
                compact={splitMode !== "single"}
                onCrosshairTime={setSyncedTs}
                onHoverNews={setHoveredNewsId}
                onSelectNewsCandle={handleFocusNews}
                onPickAlertPrice={(picked, curr) =>
                  setAlertDraft({
                    symbol,
                    price: picked,
                    kind: picked >= curr ? "above" : "below",
                    label: "",
                  })
                }
                onMarkersLayout={(coords, rect) => {
                  markerCoordsRef.current = { coords, rect };
                }}
              />
            </div>

            {splitMode !== "single" && secondaryModel && (
              <div className="relative min-h-0 min-w-0">
                <AetherCanvas
                  model={secondaryModel}
                  chartType={chartType}
                  layers={layers}
                  lang={lang}
                  theme={theme}
                  alertMode={alertMode}
                  hoveredNewsId={null}
                  selectedNewsId={null}
                  syncedTimestamp={syncedTs}
                  compact
                  onCrosshairTime={setSyncedTs}
                  onPickAlertPrice={(picked, curr) =>
                    setAlertDraft({
                      symbol: secondarySymbol,
                      price: picked,
                      kind: picked >= curr ? "above" : "below",
                      label: "",
                    })
                  }
                />
              </div>
            )}
          </div>

          {/* macOS Matte Candle-News Autopsy Popover */}
          {selectedNews && (
            <div
              className={`absolute bottom-12 left-4 z-30 w-[360px] max-w-[92%] rounded-[14px] p-4 backdrop-blur-xl border shadow-xl ${
                isLight
                  ? "bg-[#FAFAFC]/95 border-black/[0.08] text-[#1D1D1F]"
                  : "bg-[#1A1A1E]/95 border-white/[0.08] text-[#F5F5F7]"
              }`}
            >
              <div className="flex items-start justify-between gap-2 mb-2.5">
                <div className="flex items-center gap-2">
                  <span
                    className={`px-2 py-0.5 rounded-[5px] text-[10px] font-semibold uppercase ${
                      selectedNews.status === "permanent"
                        ? "bg-[#D69A3A]/15 text-[#D69A3A]"
                        : selectedNews.status === "confirmed"
                        ? "bg-[#2CA872]/15 text-[#2CA872]"
                        : "bg-[#648FFF]/15 text-[#648FFF]"
                    }`}
                  >
                    {selectedNews.status === "permanent"
                      ? dict.statusPermanent
                      : selectedNews.status === "confirmed"
                      ? dict.statusConfirmed
                      : dict.statusPending}
                  </span>
                  <span className="text-[11px] font-mono text-[#86868B]">
                    {selectedNews.timestamp_ms ? formatTimestamp(selectedNews.timestamp_ms) : "LIVE"}
                  </span>
                </div>
                <button
                  onClick={() => {
                    setSelectedNews(null);
                    setAiAutopsyText(null);
                  }}
                  className="text-[#86868B] hover:text-current text-xs px-1 cursor-pointer"
                >
                  ✕
                </button>
              </div>

              <div className="text-[13px] font-semibold leading-snug tracking-[-0.01em] mb-3">
                {lang === "tr" ? selectedNews.headline_tr : selectedNews.headline_en}
              </div>

              <div className="grid grid-cols-3 gap-2 mb-3 text-center">
                <div
                  className={`rounded-[9px] p-2 border ${
                    isLight ? "bg-[#F2F2F5] border-black/[0.05]" : "bg-[#141417] border-white/[0.05]"
                  }`}
                >
                  <div className="text-[10px] text-[#86868B]">{dict.candleMove}</div>
                  <div
                    className={`text-[12.5px] font-semibold font-mono tabular-nums ${
                      selectedNews.move_pct >= 0
                        ? isLight
                          ? "text-[#1E8E5A]"
                          : "text-[#2CA872]"
                        : isLight
                        ? "text-[#C93B47]"
                        : "text-[#D94B57]"
                    }`}
                  >
                    {selectedNews.move_pct >= 0 ? "+" : ""}
                    {selectedNews.move_pct.toFixed(2)}%
                  </div>
                </div>
                <div
                  className={`rounded-[9px] p-2 border ${
                    isLight ? "bg-[#F2F2F5] border-black/[0.05]" : "bg-[#141417] border-white/[0.05]"
                  }`}
                >
                  <div className="text-[10px] text-[#86868B]">{dict.threshold5m}</div>
                  <div className="text-[12.5px] font-semibold font-mono tabular-nums">
                    {selectedNews.threshold_pct.toFixed(2)}%
                  </div>
                </div>
                <div
                  className={`rounded-[9px] p-2 border ${
                    isLight ? "bg-[#F2F2F5] border-black/[0.05]" : "bg-[#141417] border-white/[0.05]"
                  }`}
                >
                  <div className="text-[10px] text-[#86868B]">{dict.aiScore}</div>
                  <div className="text-[12.5px] font-semibold font-mono tabular-nums text-[#648FFF]">
                    {selectedNews.score}/100
                  </div>
                </div>
              </div>

              <p
                className={`text-[11.5px] leading-relaxed mb-3 ${
                  isLight ? "text-[#6E6E73]" : "text-[#A1A1A6]"
                }`}
              >
                {aiAutopsyText || (lang === "tr" ? selectedNews.reasoning_tr : selectedNews.reasoning_en)}
              </p>

              <button
                onClick={handleAskDeepSeek}
                disabled={aiAutopsyLoading}
                className={`w-full py-2 rounded-[9px] text-[12px] font-semibold flex items-center justify-center gap-1.5 transition cursor-pointer disabled:opacity-50 border ${
                  isLight
                    ? "bg-[#1D1D1F] border-black/[0.1] text-white hover:opacity-90"
                    : "bg-[#26262B] border-white/[0.10] text-[#F5F5F7] hover:bg-[#2D2D33]"
                }`}
              >
                <Sparkles className="w-3.5 h-3.5 text-[#8AB4D8]" />
                {aiAutopsyLoading ? dict.analyzingAi : dict.askDeepSeek}
              </button>
            </div>
          )}

          {/* macOS Matte Price Alert Sheet */}
          {alertDraft && (
            <div className="absolute inset-0 z-40 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
              <div
                className={`w-[350px] rounded-[14px] border p-5 shadow-xl space-y-3.5 ${
                  isLight
                    ? "bg-[#FAFAFC] border-black/[0.08] text-[#1D1D1F]"
                    : "bg-[#17171A] border-white/[0.08] text-[#F5F5F7]"
                }`}
              >
                <div className="flex items-center justify-between">
                  <h3 className="text-[14px] font-semibold tracking-tight flex items-center gap-2">
                    <Bell className="w-4 h-4 text-[#D69A3A]" />
                    {dict.alertModalTitle}
                  </h3>
                  <button
                    onClick={() => setAlertDraft(null)}
                    className="text-[#86868B] hover:text-current text-xs cursor-pointer"
                  >
                    ✕
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label className="text-[11px] text-[#86868B] block mb-1">{dict.alertPriceLbl}</label>
                    <input
                      type="number"
                      step="0.01"
                      value={alertDraft.price}
                      onChange={(e) => setAlertDraft({ ...alertDraft, price: Number(e.target.value) })}
                      className={`w-full px-3 py-2 rounded-[8px] border text-[13px] font-mono ${
                        isLight
                          ? "bg-white border-black/[0.09] text-[#1D1D1F]"
                          : "bg-[#111113] border-white/[0.08] text-[#F5F5F7]"
                      }`}
                    />
                  </div>
                  <div>
                    <label className="text-[11px] text-[#86868B] block mb-1">{dict.alertConditionLbl}</label>
                    <select
                      value={alertDraft.kind}
                      onChange={(e) =>
                        setAlertDraft({ ...alertDraft, kind: e.target.value as "above" | "below" })
                      }
                      className={`w-full px-2.5 py-2 rounded-[8px] border text-[12px] ${
                        isLight
                          ? "bg-white border-black/[0.09] text-[#1D1D1F]"
                          : "bg-[#111113] border-white/[0.08] text-[#F5F5F7]"
                      }`}
                    >
                      <option value="above">{dict.alertConditionAbove}</option>
                      <option value="below">{dict.alertConditionBelow}</option>
                    </select>
                  </div>
                </div>

                <input
                  value={alertDraft.label}
                  onChange={(e) => setAlertDraft({ ...alertDraft, label: e.target.value })}
                  placeholder={dict.alertNotePlaceholder}
                  className={`w-full px-3 py-2 rounded-[8px] border text-[12px] placeholder:text-[#86868B] ${
                    isLight
                      ? "bg-white border-black/[0.09] text-[#1D1D1F]"
                      : "bg-[#111113] border-white/[0.08] text-[#F5F5F7]"
                  }`}
                />

                <div className="flex items-center justify-end gap-2 pt-1">
                  <button
                    onClick={() => setAlertDraft(null)}
                    className={`px-3.5 py-2 rounded-[8px] text-[12px] font-medium cursor-pointer ${iconBtn}`}
                  >
                    {dict.alertCancel}
                  </button>
                  <button
                    onClick={handleCreateAlert}
                    className={`px-4 py-2 rounded-[8px] text-[12px] font-semibold cursor-pointer border ${
                      isLight
                        ? "bg-[#1D1D1F] border-black/[0.1] text-white hover:opacity-90"
                        : "bg-[#2CA872] border-white/[0.12] text-white hover:opacity-95"
                    }`}
                  >
                    {dict.alertSubmit}
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Slim Matte Telemetry Status Bar */}
          <div
            className={`h-[32px] shrink-0 px-4 border-t flex items-center justify-between gap-3 text-[11px] overflow-x-auto ${
              isLight
                ? "bg-[#FAFAFC] border-black/[0.07] text-[#6E6E73]"
                : "bg-[#17171A] border-white/[0.065] text-[#9898A0]"
            }`}
          >
            <div className="flex items-center gap-3 shrink-0">
              <span>
                {dict.confluenceLbl}{" "}
                <b className={isLight ? "text-[#1E8E5A] font-semibold" : "text-[#2CA872] font-semibold"}>
                  {primaryModel.confluenceZones.length} {dict.zonesSuffix}
                </b>
              </span>
              <span className="opacity-25">·</span>
              <span>
                {dict.matchedCandlesLbl}{" "}
                <b className={isLight ? "text-[#1D1D1F] font-mono" : "text-[#F5F5F7] font-mono"}>
                  {primaryModel.matchedNews.length}
                </b>
              </span>
              {primaryModel.profile && (
                <>
                  <span className="opacity-25">·</span>
                  <span>
                    POC{" "}
                    <b className={isLight ? "text-[#1D1D1F] font-mono" : "text-[#F5F5F7] font-mono"}>
                      {formatPrice(primaryModel.profile.poc, primaryModel.decimals)}
                    </b>
                  </span>
                </>
              )}
              {splitMode !== "single" && (
                <>
                  <span className="opacity-25">·</span>
                  <span className="text-[#648FFF] font-medium">⇄ {dict.syncedCrosshair}</span>
                </>
              )}
            </div>
            <div className="hidden xl:block text-[10.5px] opacity-75 shrink-0">
              {dict.shortcutsHint}
            </div>
          </div>
        </section>

        {/* RIGHT NEWS INTELLIGENCE SIDEBAR */}
        <NewsIntelSidebar
          symbol={symbol}
          registry={registry}
          thresholdPct={primaryModel.thresholdPct}
          newsItems={primaryModel.newsItems}
          lang={lang}
          theme={theme}
          open={newsOpen}
          scope={newsScope}
          subFilter={newsSubFilter}
          selectedNewsId={selectedNews?.id ?? null}
          onChangeScope={setNewsScope}
          onChangeSubFilter={setNewsSubFilter}
          onHoverNews={setHoveredNewsId}
          onFocusNews={handleFocusNews}
          onSwitchSymbol={(targetSym, item) => {
            setSymbol(targetSym);
            setSelectedNews(item);
          }}
          onScrollList={recomputeTether}
        />
      </div>
    </div>
  );
}
