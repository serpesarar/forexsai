"use client";

import { feedback, useOverlayFeedback } from "@/lib/feedback";
import { mergeCoreChange, useCoreQuotes } from "@/lib/api/market";
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  Bell,
  Camera,
  ChevronDown,
  Clock3,
  Columns2,
  Eye,
  Globe,
  Layers3,
  Maximize2,
  Minimize2,
  Moon,
  Newspaper,
  Share2,
  Smartphone,
  Sparkles,
  Sun,
  X,
  Zap,
} from "lucide-react";

import { fetcher } from "@/lib/api";
import { buildApiUrl } from "@/lib/api/base";
import { useI18nStore } from "@/lib/i18n/store";
import {
  configureNativeChrome,
  hapticImpact,
  hapticSelection,
  isNativePlatform,
  setChartOrientation,
  setScreenWakeLock,
  setStatusBarVisible,
  shareChartDataUrl,
} from "@/lib/mobile/nativeBridge";
import { useMobileStore } from "@/lib/mobile/mobileStore";
import { AetherCanvas, type AetherCanvasHandle } from "./AetherCanvas";
import { CHART_TYPES, Popover, StylePicker, TopLayerRibbon, type TopLayerRibbonProps } from "./StudioControls";
import styles from "./studio.module.css";
import { linkedIndex } from "./orbit";
import { TIMEFRAMES, useAetherBundle } from "./useAetherBundle";
import { Panorama, PanoramaIcon } from "./Panorama";
import { NewsIntelSidebar } from "./NewsIntelSidebar";
import { SymbolPickerPopover, useFavoriteSymbols, type LiveQuoteEntry } from "./SymbolPickerPopover";
import {
  DEFAULT_SYMBOL_REGISTRY,
  TF_MINUTES,
  formatPrice,
  formatTimestamp,
  hydrateChartModel,
  renderAnalysisPngDataUrl,
  resolveSymbolDisplay,
  type ComputedChartModel,
} from "./chartMath";
import { AETHER_I18N, type AetherLang } from "./i18n";
import type {
  AetherCandle,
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
  hist_sr: true,
  fibo: false,
  channel: false,
  timemachine: true,
  profile_gex: true,
  confluence: true,
  signals_ema: false,
  news_pins: true,
};

// Phones start with price, key levels, forecast and news only; everything else is one tap away in the sheet.
const MOBILE_DEFAULT_LAYERS: LayerState = {
  ...DEFAULT_LAYERS,
  smc_ob: false,
  smc_struct: false,
  harmonic: false,
  profile_gex: false,
  confluence: false,
};
const MOBILE_MAX_WIDTH = 960;
const isMobileWidth = () => typeof window !== "undefined" && window.innerWidth <= MOBILE_MAX_WIDTH;

const PRESETS: Record<"smc" | "harmonic" | "macro" | "full", { chartType?: ChartType; layers: LayerState }> = {
  smc: {
    chartType: "candles",
    layers: { ...DEFAULT_LAYERS, harmonic: false, fibo: false, channel: false, signals_ema: true },
  },
  harmonic: {
    chartType: "hollow",
    layers: {
      ...DEFAULT_LAYERS,
      smc_ob: false,
      smc_struct: false,
      fibo: true,
      channel: true,
      profile_gex: false,
    },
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
      hist_sr: true,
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

const emptyLayers = Object.fromEntries(Object.keys(DEFAULT_LAYERS).map((k) => [k, false])) as LayerState;

export interface AetherChartStudioProps {
  embedded?: boolean;
  externalSymbol?: CanonicalSymbol;
  externalTimeframe?: AetherTimeframe;
  onSymbolChange?: (sym: CanonicalSymbol) => void;
}

const MIN_REAL_CANDLES = 20; // same threshold hydrateChartModel uses before it falls back to placeholder bars

function hasRealCandles(bundle: { candles?: unknown[] } | null | undefined): boolean {
  return (bundle?.candles?.length ?? 0) >= MIN_REAL_CANDLES;
}

function ChartDataVeil({ loading, tr, onRetry }: { loading: boolean; tr: boolean; onRetry: () => void }) {
  return (
    <div className={styles.dataVeil} role="status" data-testid="chart-data-veil">
      {loading ? (
        <>
          <span className={styles.veilSpinner} aria-hidden />
          <span>{tr ? "Piyasa verisi yükleniyor" : "Loading market data"}</span>
        </>
      ) : (
        <>
          <span>{tr ? "Piyasa verisi alınamadı" : "Market data is unavailable"}</span>
          <button type="button" onClick={onRetry}>
            {tr ? "Tekrar dene" : "Try again"}
          </button>
        </>
      )}
    </div>
  );
}

export function AetherChartStudio({
  embedded = false,
  externalSymbol,
  externalTimeframe,
  onSymbolChange,
}: AetherChartStudioProps = {}) {
  const storeLocale = useI18nStore((s) => s.locale);
  const setStoreLocale = useI18nStore((s) => s.setLocale);
  const lang: AetherLang = storeLocale === "en" ? "en" : "tr";
  const dict = AETHER_I18N[lang];
  const {
    keepAwakeEnabled,
    setKeepAwakeEnabled,
    landscapeCinema,
    setLandscapeCinema,
    setChartFullscreen,
  } = useMobileStore();
  const studioRef = useRef<HTMLDivElement | null>(null);
  const enteredNativeFsRef = useRef(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [fsLayersOpen, setFsLayersOpen] = useState(false);

  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [symbol, setSymbol] = useState<CanonicalSymbol>(externalSymbol ?? "NDX.INDX");
  const [timeframe, setTimeframe] = useState<AetherTimeframe>(externalTimeframe ?? "1h");
  const [isMobileViewport, setIsMobileViewport] = useState(false);
  const [chartType, setChartType] = useState<ChartType>("candles");
  const [layers, setLayers] = useState<LayerState>(DEFAULT_LAYERS);
  const [prefsReady, setPrefsReady] = useState(false);
  // Layer choices are stored separately for phones, so a desktop set-up never crowds the small screen.
  const layersPrefKeyRef = useRef<"layers" | "mobileLayers">("layers");
  const [solo, setSolo] = useState<LayerKey | null>(null);
  const visibleLayers = useMemo(() => (solo ? { ...emptyLayers, [solo]: true } : layers), [layers, solo]);
  const [activePreset, setActivePreset] = useState<string | null>(null);
  const [splitMode, setSplitMode] = useState<SplitMode>("single");

  const [savedProfiles, setSavedProfiles] = useState<SavedWorkspaceProfile[]>([]);
  const [profileNameInput, setProfileNameInput] = useState("");

  const [panorama, setPanorama] = useState(false);
  useOverlayFeedback(panorama);
  const [layersOpen, setLayersOpen] = useState(true);
  const [newsOpen, setNewsOpen] = useState(false);
  const [inspectedBar, setInspectedBar] = useState<AetherCandle | null>(null);
  const [newsColors, setNewsColors] = useState(false);
  const [newsScope, setNewsScope] = useState<"relevant" | "all">("relevant");
  const [newsSubFilter, setNewsSubFilter] = useState<"all" | "matched" | "permanent" | "confirmed">("all");
  const [hoveredNewsId, setHoveredNewsId] = useState<string | null>(null);
  const [selectedNews, setSelectedNews] = useState<NewsMarkerItem | null>(null);
  const [liveInjectedNews, setLiveInjectedNews] = useState<NewsMarkerItem[]>([]);
  const [tetherPath, setTetherPath] = useState<{ x1: number; y1: number; x2: number; y2: number } | null>(null);
  const markerCoordsRef = useRef<{ coords: MarkerScreenCoord[]; rect: DOMRect } | null>(null);

  const [syncedTs, setSyncedTs] = useState<number | null>(null);
  const [channelSpan, setChannelSpan] = useState<number | null>(null);
  const [channelExtend, setChannelExtend] = useState<number>(4);

  const [alertMode, setAlertMode] = useState(false);
  const [alertDraft, setAlertDraft] = useState<(AlertDraft & { preview: boolean }) | null>(null);
  const [aiAutopsyText, setAiAutopsyText] = useState<string | null>(null);
  const [aiAutopsyLoading, setAiAutopsyLoading] = useState(false);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const primaryCanvasRef = useRef<AetherCanvasHandle | null>(null);
  const tr = lang === "tr";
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
  // Ana sembollerde değişim MT5 saatlik mumundan gelir: toplu uçtaki günlük mum bir gün geriden gelebiliyor
  const { data: coreQuotes } = useCoreQuotes();
  const liveQuotes = useMemo(
    () => mergeCoreChange(batchQuotesPayload?.quotes ?? {}, coreQuotes ?? {}),
    [batchQuotesPayload, coreQuotes],
  );

  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const showToast = useCallback((msg: string) => {
    setToastMsg(msg);
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => {
      toastTimerRef.current = null;
      setToastMsg((prev) => (prev === msg ? null : prev));
    }, 3600);
  }, []);

  useEffect(() => {
    return () => {
      if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    };
  }, []);

  useEffect(() => {
    if (externalSymbol && externalSymbol !== symbol) {
      setSymbol(externalSymbol);
      setSelectedNews(null);
      setAiAutopsyText(null);
    }
  }, [externalSymbol]);

  useEffect(() => {
    if (externalTimeframe && TIMEFRAMES.includes(externalTimeframe) && externalTimeframe !== timeframe) {
      setTimeframe(externalTimeframe);
    }
  }, [externalTimeframe]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const syncViewport = () => {
      setIsMobileViewport(isMobileWidth());
    };
    syncViewport();
    window.addEventListener("resize", syncViewport);
    window.addEventListener("orientationchange", syncViewport);
    return () => {
      window.removeEventListener("resize", syncViewport);
      window.removeEventListener("orientationchange", syncViewport);
    };
  }, []);

  useEffect(() => {
    if (isMobileWidth()) {
      layersPrefKeyRef.current = "mobileLayers";
      setLayers(MOBILE_DEFAULT_LAYERS);
    }
    setPrefsReady(true);
    try {
      const rawPrefs = localStorage.getItem(STORAGE_PREFS_KEY);
      if (rawPrefs) {
        const parsed = JSON.parse(rawPrefs);
        setNewsColors(parsed.newsColors === true);
        if (parsed.theme === "dark" || parsed.theme === "light") setTheme(parsed.theme);
        if (!externalSymbol && parsed.symbol) setSymbol(parsed.symbol);
        if (!externalTimeframe && parsed.timeframe && TIMEFRAMES.includes(parsed.timeframe))
          setTimeframe(parsed.timeframe);
        if (parsed.chartType && CHART_TYPES.includes(parsed.chartType)) setChartType(parsed.chartType);
        const storedLayers = parsed[layersPrefKeyRef.current];
        if (storedLayers) setLayers((prev) => ({ ...prev, ...storedLayers }));
      }
      const rawProfiles = localStorage.getItem(STORAGE_PROFILES_KEY);
      if (rawProfiles) {
        const parsedProfiles = JSON.parse(rawProfiles);
        if (Array.isArray(parsedProfiles)) {
          setSavedProfiles(
            parsedProfiles.filter(
              (p): p is SavedWorkspaceProfile =>
                Boolean(p && typeof p.id === "string" && typeof p.name === "string" && p.layers && typeof p.layers === "object")
            )
          );
        }
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    if (!prefsReady) return;
    try {
      const previous = JSON.parse(localStorage.getItem(STORAGE_PREFS_KEY) || "{}");
      localStorage.setItem(
        STORAGE_PREFS_KEY,
        JSON.stringify({
          ...previous,
          theme,
          symbol,
          timeframe,
          chartType,
          newsColors,
          [layersPrefKeyRef.current]: layers,
        }),
      );
    } catch {
      // ignore
    }
  }, [prefsReady, theme, symbol, timeframe, chartType, layers, newsColors]);

  // Keep native iOS/Android StatusBar dark/light icons synchronized with Aether Studio theme
  useEffect(() => {
    configureNativeChrome(theme).catch(() => {});
    return () => {
      // Every other screen is dark; leaving a light chart must not leave dark clock icons behind
      if (theme === "light") configureNativeChrome("dark").catch(() => {});
    };
  }, [theme]);

  const enterFullscreen = useCallback(() => {
    setIsFullscreen(true);
    setFsLayersOpen(false);
    setNewsOpen(false);
    setChartFullscreen(true);
    if (typeof document !== "undefined") {
      document.body.style.overflow = "hidden";
      // CRITICAL: Never invoke DOM requestFullscreen / webkitRequestFullscreen on iOS or native
      // Capacitor apps! On iOS WKWebView, element fullscreen launches Apple's video-only
      // WKFullScreenWindowController which freezes the div at portrait width when rotated to landscape.
      // Native apps already own 100% of the physical screen via fixed inset:0 + hidden StatusBar.
      const ua = typeof navigator !== "undefined" ? navigator.userAgent : "";
      const isAppleTouch =
        /iP(ad|hone|od)/i.test(ua) ||
        (typeof navigator !== "undefined" && navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
      if (isNativePlatform()) {
        setStatusBarVisible(false).catch(() => {});
      } else if (!isAppleTouch) {
        const el = studioRef.current;
        if (el && typeof el.requestFullscreen === "function") {
          try {
            const p = el.requestFullscreen();
            if (p && typeof p.then === "function") {
              p.then(() => {
                enteredNativeFsRef.current = true;
              }).catch(() => {});
            }
          } catch {
            // graceful fallback to fixed viewport fullscreen
          }
        }
      }
    }
    hapticImpact("light").catch(() => {});
  }, [setChartFullscreen]);

  const exitFullscreen = useCallback(() => {
    setIsFullscreen(false);
    setFsLayersOpen(false);
    setChartFullscreen(false);
    enteredNativeFsRef.current = false;
    if (useMobileStore.getState().landscapeCinema) {
      setLandscapeCinema(false);
      setChartOrientation("unlock").catch(() => {});
    }
    if (isNativePlatform()) {
      setStatusBarVisible(true).catch(() => {});
    }
    if (typeof document !== "undefined") {
      document.body.style.overflow = "";
      if (document.fullscreenElement && typeof document.exitFullscreen === "function") {
        try {
          document.exitFullscreen().catch(() => {});
        } catch {
          // ignore
        }
      }
    }
    hapticImpact("light").catch(() => {});
  }, [setChartFullscreen, setLandscapeCinema]);

  const toggleFullscreen = useCallback(() => {
    if (isFullscreen) exitFullscreen();
    else enterFullscreen();
  }, [isFullscreen, enterFullscreen, exitFullscreen]);

  // Synchronize with native OS/browser fullscreen exit (e.g. pressing browser Escape)
  useEffect(() => {
    const onFsChange = () => {
      if (enteredNativeFsRef.current && !document.fullscreenElement) {
        enteredNativeFsRef.current = false;
        setIsFullscreen(false);
        setFsLayersOpen(false);
        setChartFullscreen(false);
        document.body.style.overflow = "";
      }
    };
    document.addEventListener("fullscreenchange", onFsChange);
    return () => document.removeEventListener("fullscreenchange", onFsChange);
  }, [setChartFullscreen]);

  // Unlock orientation and restore StatusBar & MobileBottomNav cleanly if user leaves Aether Studio
  useEffect(() => {
    return () => {
      if (useMobileStore.getState().chartFullscreen) {
        setChartFullscreen(false);
      }
      if (isNativePlatform()) {
        setStatusBarVisible(true).catch(() => {});
      }
      if (typeof document !== "undefined") {
        document.body.style.overflow = "";
      }
      if (useMobileStore.getState().landscapeCinema) {
        setLandscapeCinema(false);
        setChartOrientation("unlock").catch(() => {});
      }
    };
  }, [setLandscapeCinema, setChartFullscreen]);

  // Android hardware back button closes open overlays/sheets/fullscreen cleanly before navigating away
  useEffect(() => {
    const onBack = (ev: Event) => {
      if (panorama) {
        ev.preventDefault();
        setPanorama(false);
      } else if (alertDraft) {
        ev.preventDefault();
        setAlertDraft(null);
      } else if (alertMode) {
        ev.preventDefault();
        setAlertMode(false);
      } else if (newsOpen) {
        ev.preventDefault();
        setNewsOpen(false);
      } else if (isFullscreen) {
        ev.preventDefault();
        exitFullscreen();
      } else if (landscapeCinema) {
        ev.preventDefault();
        setLandscapeCinema(false);
        setChartOrientation("unlock").catch(() => {});
      }
    };
    window.addEventListener("forexsai:android-back", onBack);
    return () => window.removeEventListener("forexsai:android-back", onBack);
  }, [panorama, alertDraft, alertMode, isMobileViewport, layersOpen, newsOpen, isFullscreen, exitFullscreen, landscapeCinema, setLandscapeCinema]);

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

  const { data: primaryBundle, isFetching: primaryFetching, refetch: refetchPrimary } = useAetherBundle(symbol, timeframe);
  const lastLiveModelRef = useRef<ComputedChartModel | null>(null);
  const lastLiveSecondaryRef = useRef<ComputedChartModel | null>(null);

  const secondarySymbol: CanonicalSymbol =
    splitMode === "cross" ? (symbol === "XAUUSD" ? "NDX.INDX" : "XAUUSD") : symbol;
  const secondaryTf: AetherTimeframe = splitMode === "mtf" ? (timeframe === "5m" ? "1h" : "5m") : timeframe;

  const { data: secondaryBundle, isFetching: secondaryFetching, refetch: refetchSecondary } = useAetherBundle(
    secondarySymbol,
    secondaryTf,
    splitMode !== "single",
  );

  const primarySwitching = Boolean(primaryFetching && !primaryBundle && lastLiveModelRef.current);

  // Until real candles arrive the model holds generated placeholder bars. A trader must never read those
  // as prices, so the chart and the quote stay covered.
  const primaryNoData = !primarySwitching && !hasRealCandles(primaryBundle);
  const secondaryNoData =
    splitMode !== "single" &&
    !hasRealCandles(secondaryBundle) &&
    !(secondaryFetching && !secondaryBundle && lastLiveSecondaryRef.current);

  const primaryModel = useMemo(() => {
    // Keep last live market model on screen while switching symbol/TF so live users NEVER see a fake DEMO flash!
    if (primaryFetching && !primaryBundle && lastLiveModelRef.current) {
      return lastLiveModelRef.current;
    }
    const base = hydrateChartModel(symbol, timeframe, primaryBundle ?? null, registry, {
      lockedChannelSpan: channelSpan,
      lang,
    });
    let finalModel = base;
    if (liveInjectedNews.length && (base.isLive || liveInjectedNews.some((item) => item.source === "Demo"))) {
      const curSym = resolveSymbolDisplay(symbol, registry).symbol;
      const tfMs = TF_MINUTES[timeframe] * 60000;
      const lastCandle = base.candles[base.candles.length - 1];
      const ids = new Set(liveInjectedNews.map((item) => item.id));
      const mergedNews = [
        ...liveInjectedNews.map((item) => {
          const affectsNow = item.symbols.some((s) => resolveSymbolDisplay(s, registry).symbol === curSym);
          const timestamp = item.timestamp_ms;
          let index = -1;
          if (affectsNow && base.candles.length > 0) {
            if (timestamp) {
              index = base.candles.findIndex((c) => c.timestamp <= timestamp && timestamp < c.timestamp + tfMs);
              if (
                index < 0 &&
                lastCandle &&
                (item.source === "Demo" || Math.abs(timestamp - lastCandle.timestamp) <= Math.max(tfMs * 3, 7_200_000))
              ) {
                index = base.candles.length - 1;
              }
            } else if (item.source === "Demo") {
              index = base.candles.length - 1;
            }
          }
          return { ...item, affects_current: affectsNow, candle_index: index < 0 ? null : index };
        }),
        ...base.newsItems.filter((item) => !ids.has(item.id)),
      ];
      const matched = mergedNews.filter((n) => n.affects_current && n.candle_index !== null);
      finalModel = { ...base, newsItems: mergedNews, matchedNews: matched };
    }
    if (finalModel.isLive) {
      lastLiveModelRef.current = finalModel;
    }
    return finalModel;
  }, [symbol, timeframe, primaryBundle, primaryFetching, liveInjectedNews, registry, channelSpan, lang]);

  const secondaryModel = useMemo(() => {
    if (splitMode === "single") return null;
    if (secondaryFetching && !secondaryBundle && lastLiveSecondaryRef.current) {
      return lastLiveSecondaryRef.current;
    }
    const hydrated = hydrateChartModel(secondarySymbol, secondaryTf, secondaryBundle ?? null, registry, { lang });
    if (hydrated.isLive) lastLiveSecondaryRef.current = hydrated;
    return hydrated;
  }, [splitMode, secondarySymbol, secondaryTf, secondaryBundle, secondaryFetching, registry, lang]);

  useEffect(() => {
    setSelectedNews((prev) => prev && (primaryModel.newsItems.find((item) => item.id === prev.id) ?? null));
  }, [primaryModel.newsItems]);

  // Live SSE subscription to 5-minute News Impact Verifier
  useEffect(() => {
    if (!primaryModel.isLive) return;
    let es: EventSource | null = null;
    try {
      es = new EventSource(buildApiUrl("/api/aether/impact-stream"));
      const handleEvent = (ev: MessageEvent) => {
        try {
          const data = JSON.parse(ev.data);
          if (!data?.id) return;
          if (data.status === "dismissed") {
            setLiveInjectedNews((prev) => prev.filter((p) => p.id !== data.id));
            return;
          }
          const curSym = resolveSymbolDisplay(symbol, registry).symbol;
          const evSyms: string[] = Array.isArray(data.symbols) && data.symbols.length
            ? data.symbols
            : data.symbol
              ? [data.symbol]
              : [];
          const affects = evSyms.some((s) => resolveSymbolDisplay(s, registry).symbol === curSym);
          const mapped: NewsMarkerItem = {
            id: data.id,
            headline_tr: data.headline_tr || data.headline_en,
            headline_en: data.headline_en || data.headline_tr,
            source: data.source || "Newsfeed SSE",
            latency_s: data.latency_s ?? 0.5,
            timestamp_ms: data.timestamp_ms ?? Date.now(),
            symbols: evSyms.length ? evSyms : [curSym],
            affects_current: affects,
            candle_index: null,
            status: data.status,
            direction: data.direction || "neutral",
            news_tone: data.news_tone ?? "neutral",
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
  }, [symbol, registry, primaryModel.isLive]);

  const recomputeTether = useCallback(() => {
    const targetId = hoveredNewsId || selectedNews?.id;
    if (isMobileViewport || !targetId || !newsOpen || !visibleLayers.news_pins || !markerCoordsRef.current) {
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
    const canvasRect =
      primaryCanvasRef.current?.getCanvas()?.getBoundingClientRect() ?? markerCoordsRef.current.rect;
    const list = document.getElementById("aether-news-scroll")?.getBoundingClientRect();
    if (
      !list ||
      cardRect.bottom < Math.max(0, list.top) ||
      cardRect.top > Math.min(list.bottom, window.innerHeight)
    ) {
      setTetherPath(null);
      return;
    }
    const path = {
      x1: cardRect.left,
      y1: cardRect.top + Math.min(28, cardRect.height / 2),
      x2: canvasRect.left + hb.x,
      y2: canvasRect.top + hb.y,
    };
    setTetherPath((prev) =>
      prev && prev.x1 === path.x1 && prev.y1 === path.y1 && prev.x2 === path.x2 && prev.y2 === path.y2
        ? prev
        : path,
    );
  }, [hoveredNewsId, selectedNews, newsOpen, visibleLayers.news_pins, isMobileViewport]);

  const updateMarkers = useCallback(
    (coords: MarkerScreenCoord[], rect: DOMRect) => {
      markerCoordsRef.current = { coords, rect };
      if (hoveredNewsId || selectedNews) recomputeTether();
    },
    [recomputeTether, hoveredNewsId, selectedNews],
  );

  useEffect(() => {
    recomputeTether();
    if (!hoveredNewsId && !selectedNews) return;
    window.addEventListener("scroll", recomputeTether, true);
    return () => window.removeEventListener("scroll", recomputeTether, true);
  }, [recomputeTether, hoveredNewsId, selectedNews, newsScope, newsSubFilter]);

  const changeSymbol = (sym: string) => {
    setSymbol(sym);
    onSymbolChange?.(sym);
    hapticSelection().catch(() => {});
  };

  const changeLayer = (key: LayerKey, value: boolean) => {
    setSolo(null);
    setActivePreset(null);
    setLayers((prev) => ({ ...prev, [key]: value }));
    hapticSelection().catch(() => {});
  };

  useEffect(() => {
    setSelectedNews(null);
    setHoveredNewsId(null);
    setAiAutopsyText(null);
    setLiveInjectedNews([]);
    setAlertDraft(null);
    setSyncedTs(null);
    setChannelSpan(null);
  }, [symbol, timeframe]);

  const focusPrevNewsRef = useRef(false);
  const isFocusMode = !layersOpen && !newsOpen;
  const toggleFocusMode = useCallback(() => {
    if (!layersOpen) {
      setLayersOpen(true);
      if (focusPrevNewsRef.current) setNewsOpen(true);
    } else {
      focusPrevNewsRef.current = newsOpen;
      setLayersOpen(false);
      setNewsOpen(false);
    }
  }, [layersOpen, newsOpen]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (e.key !== "Escape" && (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA")) return;
      if (panorama) {
        if (e.key === "Escape" && !e.defaultPrevented) {
          e.preventDefault();
          setPanorama(false);
        }
        return;
      }
      if (e.metaKey || e.ctrlKey || e.altKey || document.querySelector('[role="dialog"]')) return;
      if (e.key === "Escape") {
        setSolo(null);
        setAlertMode(false);
        setAlertDraft(null);
        if (selectedNews) {
          setSelectedNews(null);
        } else if (newsOpen) {
          setNewsOpen(false);
        } else if (isFullscreen) {
          exitFullscreen();
        }
      } else if (e.key.toLowerCase() === "p" && !e.repeat && !(e.target as HTMLElement)?.isContentEditable) {
        setPanorama(true);
      } else if (!embedded && e.key >= "1" && e.key <= "7") {
        setChartType(CHART_TYPES[Number(e.key) - 1]);
        setActivePreset(null);
      } else if (e.key.toLowerCase() === "r") {
        primaryCanvasRef.current?.resetView();
      } else if (e.key.toLowerCase() === "f") {
        toggleFocusMode();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggleFocusMode, embedded, isMobileViewport, panorama, selectedNews, newsOpen, isFullscreen, exitFullscreen]);

  const handleFocusNews = useCallback(
    (item: NewsMarkerItem) => {
      const index = linkedIndex(item, primaryModel.candles);
      setSolo(null);
      setSelectedNews(item);
      if (index !== null) {
        setLayers((prev) => (prev.news_pins ? prev : { ...prev, news_pins: true }));
        primaryCanvasRef.current?.focusCandleIndex(index);
      }
      setTimeout(() => {
        const el = document.getElementById(`aether-news-card-${item.id}`)?.parentElement;
        const scroller = document.getElementById("aether-news-scroll");
        if (!el || !scroller) return;
        const card = el.getBoundingClientRect();
        const list = scroller.getBoundingClientRect();
        if (card.top >= list.top && card.bottom <= list.bottom) return;
        scroller.scrollTo?.({
          top: scroller.scrollTop + card.top - list.top - 8,
          behavior: window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
        });
      }, 30);
    },
    [primaryModel.candles],
  );

  const handleTrigger5mTest = async () => {
    const cfg = resolveSymbolDisplay(symbol, registry, primaryBundle?.profile);
    const simMove = +(cfg.threshold_pct * 2.1).toFixed(2);
    try {
      if (!primaryModel.isLive) throw new Error("Local preview");
      const res = await fetcher<{ ok: boolean; marker?: Record<string, any> }>("/api/aether/verify-event", {
        method: "POST",
        body: JSON.stringify({
          symbol,
          headline_en: `DEMO: Verification test on ${cfg.label}`,
          headline_tr: `DEMO: ${cfg.label} doğrulama testi`,
          source: "Demo",
          score: 91,
          direction: "up",
          verify_delay_s: 3,
          simulated_move_pct: simMove,
        }),
      });
      if (res?.marker?.id) {
        const m = res.marker;
        const lastIdx = Math.max(0, primaryModel.candles.length - 1);
        const immediateItem: NewsMarkerItem = {
          id: String(m.id),
          headline_tr: String(m.headline_tr || m.headline_en || `DEMO: ${cfg.label} doğrulama testi`),
          headline_en: String(m.headline_en || m.headline_tr || `DEMO: Verification test on ${cfg.label}`),
          source: String(m.source || "Demo"),
          latency_s: Number(m.latency_s ?? 0.4),
          timestamp_ms: Number(m.timestamp_ms ?? Date.now()),
          symbols: Array.isArray(m.symbols) && m.symbols.length ? m.symbols : [symbol],
          affects_current: true,
          candle_index: lastIdx,
          status: (m.status as NewsMarkerItem["status"]) || "pending",
          direction: (m.direction as NewsMarkerItem["direction"]) || "up",
          news_tone: (m.news_tone as NewsMarkerItem["news_tone"]) || "positive",
          move_pct: Number(m.move_pct || 0),
          threshold_pct: Number(m.threshold_pct || cfg.threshold_pct),
          score: Number(m.score || 91),
          reasoning_tr: String(m.reasoning_tr || ""),
          reasoning_en: String(m.reasoning_en || ""),
        };
        setLiveInjectedNews((prev) => (prev.some((x) => x.id === immediateItem.id) ? prev : [immediateItem, ...prev].slice(0, 20)));
        handleFocusNews(immediateItem);
      }
      showToast(dict.simStarted);
    } catch {
      const id = `sim_local_${Date.now()}`;
      const lastIdx = Math.max(0, primaryModel.candles.length - 1);
      const pendingItem: NewsMarkerItem = {
        id,
        headline_tr: `SON DAKİKA: ${cfg.label} için 5dk doğrulama testi başlatıldı`,
        headline_en: `BREAKING: 5m verification test started for ${cfg.label}`,
        source: "Demo",
        latency_s: 0.4,
        timestamp_ms: Date.now(),
        symbols: [symbol],
        affects_current: true,
        candle_index: lastIdx,
        status: "pending",
        direction: "up",
        news_tone: "positive",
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

  const requestId = useRef(0);
  useEffect(() => {
    requestId.current += 1;
    setAiAutopsyText(null);
    setAiAutopsyLoading(false);
  }, [selectedNews?.id, symbol, timeframe, lang]);

  const handleAskDeepSeek = async () => {
    const request = ++requestId.current;
    if (
      !selectedNews ||
      selectedNews.candle_index === null ||
      !primaryModel.isLive ||
      selectedNews.source === "Demo"
    )
      return;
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
      if (request === requestId.current) setAiAutopsyText(res.explanation);
    } catch {
      if (request === requestId.current)
        setAiAutopsyText(lang === "tr" ? selectedNews.reasoning_tr : selectedNews.reasoning_en);
    } finally {
      if (request === requestId.current) setAiAutopsyLoading(false);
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
    feedback.emit("success");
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
    if (!alertDraft || !canSaveAlert) return;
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
      feedback.emit("success");
    } catch {
      showToast(dict.alertAuthWarn);
      feedback.emit("warning");
    } finally {
      setAlertDraft(null);
      setAlertMode(false);
    }
  };

  const handleExportPng = async () => {
    const cv = primaryCanvasRef.current?.getCanvas();
    if (!cv) return;
    const last = primaryModel.candles[primaryModel.candles.length - 1];
    const priceTxt = formatPrice(last?.close ?? 0, primaryModel.decimals);
    const rendered = renderAnalysisPngDataUrl(cv, {
      symbol,
      timeframe,
      chartType: dict.chartTypes[chartType].short,
      price: priceTxt,
      lang,
      theme,
      layersCount: Object.values(visibleLayers).filter(Boolean).length,
      preview: !primaryModel.isLive,
    });
    if (!rendered) return;
    const mode = await shareChartDataUrl(
      rendered.dataUrl,
      rendered.filename,
      `ForexSAI · ${symbol} (${timeframe.toUpperCase()})`,
      `${symbol} · ${priceTxt} · Aether Studio`,
    );
    showToast(mode === "download" ? dict.exportSuccess : dict.shareSuccess);
    feedback.emit("success");
  };

  const handleToggleWakeLock = async () => {
    const next = !keepAwakeEnabled;
    await setScreenWakeLock(next);
    setKeepAwakeEnabled(next);
    await hapticSelection();
    showToast(next ? dict.wakeLockOn : dict.wakeLockOff);
  };

  const handleToggleLandscape = async () => {
    const next = !landscapeCinema;
    setLandscapeCinema(next);
    if (next) {
      enterFullscreen();
      await setChartOrientation("landscape");
    } else {
      exitFullscreen();
      await setChartOrientation("unlock");
    }
    await hapticImpact("light");
  };

  const lastBar = primaryModel.candles[primaryModel.candles.length - 1];
  const priceChangePct = liveQuotes[symbol]?.change_pct ?? null;
  const instrument = resolveSymbolDisplay(symbol, registry, primaryBundle?.profile);
  const alertDecimals = alertDraft ? resolveSymbolDisplay(alertDraft.symbol, registry).decimals : primaryModel.decimals;
  const alertStep = Math.pow(10, -alertDecimals).toFixed(alertDecimals);
  const canSaveAlert =
    alertDraft && !alertDraft.preview && alertDraft.price > 0 && Number.isFinite(alertDraft.price);
  const targetNews = primaryModel.newsItems.find((item) => item.id === (hoveredNewsId || selectedNews?.id));
  const tetherColor = !newsColors
    ? isLight
      ? "#af3039"
      : "#ff928c"
    : targetNews?.news_tone === "positive"
      ? "var(--up)"
      : targetNews?.news_tone === "negative"
        ? "var(--down)"
        : "var(--muted)";
  const splitLabel =
    splitMode === "single"
      ? dict.splitSingle
      : splitMode === "mtf"
        ? dict.splitMtf.split(" (")[0] + " · " + secondaryTf
        : dict.splitCross.split(" (")[0] + " · " + secondaryModel?.label;
  const iconBtn = isLight
    ? "bg-[#F2F2F7] hover:bg-[#E6E6EC] border border-black/[0.06] text-[#1D1D1F]"
    : "bg-raised hover:bg-[#27272D] border border-white/[0.065] text-[#D1D1D6] hover:text-ink";

  const timeframeButtons = TIMEFRAMES.map((tf) => (
    <button
      key={tf}
      type="button"
      aria-pressed={timeframe === tf}
      onClick={() => {
        setTimeframe(tf);
        hapticSelection().catch(() => {});
      }}
    >
      {tf}
    </button>
  ));
  const stylePicker = (
    <StylePicker
      lang={lang}
      value={chartType}
      change={(type) => {
        setChartType(type);
        setActivePreset(null);
      }}
    />
  );
  const ribbonProps: Omit<TopLayerRibbonProps, "compact"> = {
    lang,
    layers,
    model: primaryModel,
    activePreset,
    solo,
    setSolo,
    channelSpan,
    setChannelSpan,
    channelExtend,
    setChannelExtend,
    onFitChannel: () => primaryCanvasRef.current?.fitChannel(),
    applyPreset: (id) => {
    const preset = PRESETS[id];
    if (preset.chartType) setChartType(preset.chartType);
    setActivePreset(id);
    setLayers(preset.layers);
    setSolo(null);
    hapticSelection().catch(() => {});
  },
    clear: () => {
    setActivePreset(null);
    setLayers(emptyLayers);
    setSolo(null);
  },
    toggle: (key) => changeLayer(key, !layers[key]),
    name: profileNameInput,
    setName: setProfileNameInput,
    profiles: savedProfiles,
    save: handleSaveProfile,
    remove: handleDeleteProfile,
    restore: (p) => {
    setChartType(p.chartType);
    setLayers({ ...DEFAULT_LAYERS, ...p.layers });
    setActivePreset(null);
    setSolo(null);
    showToast(dict.profileLoaded);
  },
  };

  return (
    <div
      ref={studioRef}
      style={{
        fontFamily: "-apple-system, BlinkMacSystemFont, 'SF Pro Display', 'SF Pro Text', Inter, sans-serif",
      }}
      data-theme={theme}
      data-embedded={embedded ? "true" : "false"}
      data-fullscreen={isFullscreen ? "true" : "false"}
      data-aether-interactive="true"
      data-mobile={isMobileViewport ? "true" : "false"}
      className={`${styles.studio} relative flex flex-col ${
        embedded
          ? "!h-full w-full"
          : "h-[100dvh] w-full pt-[env(safe-area-inset-top)] pb-[calc(55px+env(safe-area-inset-bottom))] md:pb-[env(safe-area-inset-bottom)]"
      } ${landscapeCinema || isFullscreen ? "!pb-[env(safe-area-inset-bottom)]" : ""} overflow-hidden transition-colors ${
        isLight ? "bg-[#F7F7F9] text-[#14161C]" : "bg-canvas text-ink"
      }`}
    >
      {panorama && (
        <Panorama
          key={symbol + timeframe}
          secondary={secondaryModel}
          registry={registry}
          model={primaryModel}
          chartType={chartType}
          theme={theme}
          lang={lang}
          layers={visibleLayers}
          clean={emptyLayers}
          onClose={() => setPanorama(false)}
          onSelectNews={handleFocusNews}
        />
      )}
      {/* Subtle Hairline Architectural Tether */}
      {tetherPath && (
        <svg className={styles.tether}>
          <path
            d={`M ${tetherPath.x1} ${tetherPath.y1} C ${tetherPath.x1 - 72} ${tetherPath.y1}, ${tetherPath.x2 + 72} ${tetherPath.y2}, ${tetherPath.x2} ${tetherPath.y2}`}
            fill="none"
            stroke={tetherColor}
            strokeWidth="1.5"
            strokeDasharray="2 6"
            strokeLinecap="round"
          />
          <circle cx={tetherPath.x1} cy={tetherPath.y1} r="3.2" fill={tetherColor} />
          <circle
            cx={tetherPath.x2}
            cy={tetherPath.y2}
            r="4.5"
            fill="none"
            stroke={tetherColor}
            strokeWidth="1.5"
          />
        </svg>
      )}

      {/* Space Black Matte Floating Toast */}
      {toastMsg && (
        <div
          role="status"
          className={`fixed ${
            landscapeCinema || embedded
              ? "bottom-5"
              : "bottom-[calc(76px+env(safe-area-inset-bottom))] md:bottom-7"
          } right-4 md:right-7 z-50 px-3.5 py-2 rounded-[10px] text-[12px] font-medium backdrop-blur-xl border shadow-2xl ${
            isLight
              ? "bg-white/95 border-black/[0.08] text-[#1D1D1F]"
              : "bg-raised/95 border-white/[0.11] text-ink"
          }`}
        >
          {toastMsg}
        </div>
      )}

      {/* ROW 1: 2026 LIQUID GLASS COMMAND BAR OR IMMERSIVE FULLSCREEN TOP BAR */}
      {isFullscreen ? (
        <div className={styles.fsHud} data-testid="aether-fullscreen-hud">
          <SymbolPickerPopover
            registry={registry}
            activeSymbol={symbol}
            onSelect={changeSymbol}
            quotes={liveQuotes}
            lang={lang}
            isLight={isLight}
            compactTrigger
            enableShortcut={!panorama}
            renderTrigger={(openPicker) => (
              <button
                type="button"
                className={styles.fsPill}
                aria-label={`${primaryModel.label} · ${dict.allMarketsBtn} (${registry.length})`}
                onClick={openPicker}
              >
                {inspectedBar && !isMobileViewport ? (
                  <span className={styles.islandOhlc}>
                    <time>{formatTimestamp(inspectedBar.timestamp, timeframe)}</time>
                    <b>
                      <span>{tr ? "A" : "O"}</span>
                      {formatPrice(inspectedBar.open, primaryModel.decimals)}
                    </b>
                    <b>
                      <span>{tr ? "Y" : "H"}</span>
                      {formatPrice(inspectedBar.high, primaryModel.decimals)}
                    </b>
                    <b>
                      <span>{tr ? "D" : "L"}</span>
                      {formatPrice(inspectedBar.low, primaryModel.decimals)}
                    </b>
                    <b>
                      <span>{tr ? "K" : "C"}</span>
                      {formatPrice(inspectedBar.close, primaryModel.decimals)}
                    </b>
                  </span>
                ) : (
                  <>
                    <span
                      className={styles.islandDot}
                      style={{ color: primaryModel.isLive ? "var(--up)" : "var(--gold)", background: "currentColor" }}
                      aria-hidden
                    />
                    <span className={styles.islandSym}>{primaryModel.label}</span>
                    <span className={styles.islandPrice}>
                      {primaryNoData ? "—" : formatPrice(lastBar?.close ?? 0, primaryModel.decimals)}
                    </span>
                    <span
                      className={styles.islandDelta}
                      style={{ color: (priceChangePct ?? 0) >= 0 ? "var(--up)" : "var(--down)" }}
                    >
                      {primaryNoData || priceChangePct === null ? "" : `${priceChangePct >= 0 ? "+" : ""}${priceChangePct.toFixed(2)}%`}
                    </span>
                    <span
                      style={{
                        fontSize: 10,
                        fontWeight: 700,
                        color: "var(--muted)",
                        paddingLeft: 5,
                        borderLeft: "1px solid var(--line-strong)",
                      }}
                    >
                      {timeframe.toUpperCase()}
                    </span>
                    <ChevronDown size={11} className={styles.islandChev} />
                  </>
                )}
              </button>
            )}
          />

          <div className={styles.fsActions}>
            <div className={`${styles.timeframes} ${styles.desktopOnly}`} style={{ marginRight: 2 }}>
              {timeframeButtons}
            </div>
            <button
              type="button"
              data-testid="fs-layers-toggle"
              className={`${styles.fsBtn} ${styles.desktopOnly}`}
              aria-pressed={fsLayersOpen}
              aria-label={dict.toggleLayers}
              title={dict.toggleLayers}
              onClick={() => setFsLayersOpen((v) => !v)}
            >
              <Layers3 size={13} />
            </button>
            <button
              type="button"
              data-testid="exit-fullscreen-btn"
              className={`${styles.fsBtn} ${styles.fsExitBtn}`}
              aria-label={dict.exitFullscreenBtn}
              title={dict.exitFullscreenBtn}
              onClick={exitFullscreen}
            >
              <Minimize2 size={13} />
              <span>{tr ? "Çık" : "Exit"}</span>
            </button>
          </div>
        </div>
      ) : (
      <header className={styles.header}>
        {!embedded && (
          <Link href="/" className={styles.brand} title={dict.backDashboard}>
            <svg width="20" height="20" viewBox="0 0 32 32" aria-hidden>
              <path fill="#a1a1aa" d="M1 27 14.5 3h5L6 27Z" />
              <path fill="#f5f5f7" d="M12 27 22 9l3 5-7.3 13Z" />
              <path fill="#636366" d="m23 27 4.5-8 4.5 8Z" />
            </svg>
            <span>
              Aether <em>Studio</em>
            </span>
          </Link>
        )}

        {/* Borderless Apple Stocks Typographic Instrument & Live Price / OHLC Readout */}
        <div className={styles.islandWrap}>
          <SymbolPickerPopover
            registry={registry}
            activeSymbol={symbol}
            onSelect={changeSymbol}
            quotes={liveQuotes}
            lang={lang}
            isLight={isLight}
            compactTrigger
            enableShortcut={!panorama}
            renderTrigger={(openPicker) => (
              <button
                type="button"
                className={styles.islandPill}
                data-inspecting={Boolean(inspectedBar)}
                aria-label={`${primaryModel.label} · ${dict.allMarketsBtn} (${registry.length})`}
                title={`${instrument.full_name} — ${dict.allMarketsBtn} (${registry.length}) ⌘K`}
                onClick={openPicker}
              >
                {inspectedBar && !isMobileViewport ? (
                  <span className={styles.islandOhlc}>
                    <time>{formatTimestamp(inspectedBar.timestamp, timeframe)}</time>
                    <b>
                      <span>{tr ? "A" : "O"}</span>
                      {formatPrice(inspectedBar.open, primaryModel.decimals)}
                    </b>
                    <b>
                      <span>{tr ? "Y" : "H"}</span>
                      {formatPrice(inspectedBar.high, primaryModel.decimals)}
                    </b>
                    <b>
                      <span>{tr ? "D" : "L"}</span>
                      {formatPrice(inspectedBar.low, primaryModel.decimals)}
                    </b>
                    <b>
                      <span>{tr ? "K" : "C"}</span>
                      {formatPrice(inspectedBar.close, primaryModel.decimals)}
                    </b>
                  </span>
                ) : (
                  <>
                    <span
                      className={styles.islandDot}
                      style={{ color: primaryModel.isLive ? "var(--up)" : "var(--gold)", background: "currentColor" }}
                      aria-hidden
                    />
                    <span className={styles.islandSym}>{primaryModel.label}</span>
                    <span className={styles.islandPrice}>
                      {primaryNoData ? "—" : formatPrice(lastBar?.close ?? 0, primaryModel.decimals)}
                    </span>
                    <span
                      className={styles.islandDelta}
                      style={{ color: (priceChangePct ?? 0) >= 0 ? "var(--up)" : "var(--down)" }}
                    >
                      {primaryNoData || priceChangePct === null ? "" : `${priceChangePct >= 0 ? "+" : ""}${priceChangePct.toFixed(2)}%`}
                    </span>
                    <ChevronDown size={11} className={styles.islandChev} />
                  </>
                )}
              </button>
            )}
          />
        </div>

        {/* Inline Timeframes & Chart Style (Desktop >= 961px) */}
        <div className={`${styles.timeCluster} ${styles.desktopTime}`}>
          <div className={styles.timeframes}>
            {timeframeButtons}
          </div>
          {stylePicker}
        </div>

        <div className={styles.spacer} />

        {/* Right Minimalist Uniform Apple Monochrome Controls */}
        <button
          className={`${styles.tool} ${styles.desktopOnly}`}
          aria-label="Panorama"
          aria-keyshortcuts="P"
          aria-haspopup="dialog"
          title="Panorama (P)"
          onClick={() => setPanorama(true)}
        >
          <PanoramaIcon />
          <span className={styles.wide}>Panorama</span>
        </button>

        <button
          className={`${styles.tool} ${styles.desktopOnly}`}
          aria-label={splitLabel}
          title={splitLabel}
          aria-pressed={splitMode !== "single"}
          onClick={() => setSplitMode((m) => (m === "single" ? "mtf" : m === "mtf" ? "cross" : "single"))}
        >
          <Columns2 size={14} />
          <span className={styles.wide}>{splitLabel}</span>
        </button>

        <button
          className={styles.tool}
          aria-pressed={newsOpen}
          title={dict.newsBtn}
          onClick={() => setNewsOpen((v) => !v)}
        >
          <Newspaper size={14} />
          <span className={styles.wide}>{dict.newsBtn}</span>
          {primaryModel.matchedNews.length > 0 && (
            <span className={styles.newsBadge}>{primaryModel.matchedNews.length}</span>
          )}
        </button>

        <button
          className={`${styles.tool} ${styles.desktopOnly}`}
          title={isLight ? dict.themeMatteDark : dict.themeMatteLight}
          onClick={() => setTheme(isLight ? "dark" : "light")}
        >
          {isLight ? <Moon size={14} /> : <Sun size={14} />}
        </button>

        {!embedded && (
          <button
            className={`${styles.tool} ${styles.desktopOnly}`}
            onClick={() => setStoreLocale(tr ? "en" : "tr")}
          >
            {lang.toUpperCase()}
          </button>
        )}

        <button
          className={styles.alert}
          aria-pressed={alertMode}
          title={dict.alertMode}
          onClick={() => setAlertMode(!alertMode)}
        >
          <Bell size={13} />
          <span>{dict.alertMode}</span>
        </button>

        {/* Dedicated 1-Tap Fullscreen Trigger (Web + Mobile App!) */}
        <button
          type="button"
          data-testid="enter-fullscreen-btn"
          className={styles.fsTrigger}
          aria-label={dict.fullscreenBtn}
          aria-pressed={isFullscreen}
          title={dict.fullscreenBtn}
          onClick={toggleFullscreen}
        >
          <Maximize2 size={13} />
          <span className={styles.wide}>{dict.fullscreenBtn}</span>
        </button>

        <Popover title={tr ? "Diğer araçlar" : "More tools"}>
          <button aria-pressed={isFullscreen} onClick={toggleFullscreen}>
            {isFullscreen ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
            {isFullscreen ? dict.exitFullscreenBtn : dict.fullscreenBtn}
          </button>
          {isMobileViewport && (
            <button onClick={() => setPanorama(true)}>
              <PanoramaIcon />
              Panorama
            </button>
          )}
          <button
            aria-pressed={splitMode !== "single"}
            onClick={() => setSplitMode((m) => (m === "single" ? "mtf" : m === "mtf" ? "cross" : "single"))}
          >
            <Columns2 size={14} />
            {splitLabel}
          </button>
          <button onClick={handleExportPng}>
            {isMobileViewport ? <Share2 size={14} /> : <Camera size={14} />}
            {dict.shareChart}
          </button>
          <button onClick={() => setTheme(isLight ? "dark" : "light")}>
            {isLight ? <Moon size={14} /> : <Sun size={14} />}
            {isLight ? dict.themeMatteDark : dict.themeMatteLight}
          </button>
          {!embedded && (
            <button onClick={() => setStoreLocale(tr ? "en" : "tr")}>
              <Globe size={14} />
              {tr ? "English (EN)" : "Türkçe (TR)"}
            </button>
          )}
          <button aria-pressed={isFocusMode} onClick={toggleFocusMode}>
            {isFocusMode ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
            {isFocusMode ? dict.exitFocusMode : dict.focusMode}
          </button>
          <button aria-pressed={keepAwakeEnabled} onClick={handleToggleWakeLock}>
            <Eye size={14} />
            {keepAwakeEnabled ? dict.wakeLockOn : dict.wakeLockOff}
          </button>
          {isMobileViewport && (
            <button aria-pressed={landscapeCinema} onClick={handleToggleLandscape}>
              <Smartphone size={14} />
              {landscapeCinema ? dict.exitLandscape : dict.landscapeMode}
            </button>
          )}
          <button onClick={handleTrigger5mTest}>
            <Zap size={14} />
            {dict.simBreaking}
          </button>
        </Popover>
      </header>
      )}

      {/* ROW 2: phones get an always-visible timeframe bar; wider screens get the layer ribbon */}
      {isMobileViewport ? (
        <div className={styles.mobileBar} data-testid="mobile-timeframe-bar">
          <div className={styles.timeframes} role="group" aria-label={tr ? "Zaman dilimi" : "Timeframe"}>
            {timeframeButtons}
          </div>
          {stylePicker}
          <TopLayerRibbon compact {...ribbonProps} />
        </div>
      ) : (
        (isFullscreen ? fsLayersOpen : layersOpen) && <TopLayerRibbon {...ribbonProps} />
      )}

      <div className={styles.workspace}>
        {isMobileViewport && newsOpen && (
          <button
            aria-label={dict.closeSheet}
            className={styles.shade}
            onClick={() => setNewsOpen(false)}
          />
        )}
        <section className={styles.stage}>
          {solo && (
            <button className={styles.soloNotice} onClick={() => setSolo(null)}>
              <Eye size={14} />
              {dict.layers[solo].name} · {tr ? "Geri dön" : "Restore"} <X size={13} />
            </button>
          )}
          {isMobileViewport && inspectedBar && (
            <div className={styles.inspectStrip} role="status">
              <time>{formatTimestamp(inspectedBar.timestamp, timeframe)}</time>
              {(
                [
                  [tr ? "A" : "O", inspectedBar.open],
                  [tr ? "Y" : "H", inspectedBar.high],
                  [tr ? "D" : "L", inspectedBar.low],
                  [tr ? "K" : "C", inspectedBar.close],
                ] as const
              ).map(([label, price]) => (
                <span key={label}>
                  {label} <b>{formatPrice(price, primaryModel.decimals)}</b>
                </span>
              ))}
            </div>
          )}
          <div
            className={`flex-1 min-h-0 grid ${
              splitMode === "single"
                ? "grid-cols-1"
                : `grid-cols-1 grid-rows-2 lg:grid-rows-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x ${
                    isLight ? "divide-black/[0.08]" : "divide-white/[0.08]"
                  }`
            }`}
          >
            <div className="relative min-h-0 min-w-0">
              {primarySwitching && <div className={styles.loadingBar} aria-hidden />}
              <AetherCanvas
                ref={primaryCanvasRef}
                model={primaryModel}
                chartType={chartType}
                layers={visibleLayers}
                lang={lang}
                theme={theme}
                alertMode={alertMode}
                hoveredNewsId={hoveredNewsId}
                selectedNewsId={selectedNews?.id ?? null}
                syncedTimestamp={syncedTs}
                compact={splitMode !== "single"}
                channelExtendBars={channelExtend}
                onChangeChannelSpan={setChannelSpan}
                onInspectBar={setInspectedBar}
                onCrosshairTime={setSyncedTs}
                onHoverNews={setHoveredNewsId}
                onSelectNewsCandle={handleFocusNews}
                onPickAlertPrice={(picked, curr) =>
                  setAlertDraft({
                    symbol,
                    preview: !primaryModel.isLive,
                    price: picked,
                    kind: picked >= curr ? "above" : "below",
                    label: "",
                  })
                }
                onMarkersLayout={updateMarkers}
              />
              {primaryNoData && (
                <ChartDataVeil loading={primaryFetching} tr={tr} onRetry={() => void refetchPrimary()} />
              )}
            </div>

            {splitMode !== "single" && secondaryModel && (
              <div className="relative min-h-0 min-w-0">
                {secondaryFetching && !secondaryBundle && <div className={styles.loadingBar} aria-hidden />}
                <AetherCanvas
                  model={secondaryModel}
                  chartType={chartType}
                  layers={visibleLayers}
                  lang={lang}
                  theme={theme}
                  alertMode={alertMode}
                  hoveredNewsId={null}
                  selectedNewsId={null}
                  syncedTimestamp={syncedTs}
                  compact
                  channelExtendBars={channelExtend}
                  onCrosshairTime={setSyncedTs}
                  onPickAlertPrice={(picked, curr) =>
                    setAlertDraft({
                      symbol: secondarySymbol,
                      preview: !secondaryModel.isLive,
                      price: picked,
                      kind: picked >= curr ? "above" : "below",
                      label: "",
                    })
                  }
                />
                {secondaryNoData && (
                  <ChartDataVeil loading={secondaryFetching} tr={tr} onRetry={() => void refetchSecondary()} />
                )}
              </div>
            )}
          </div>

          {/* macOS Matte Candle-News Autopsy Popover */}
          {selectedNews && !newsOpen && (
            <div
              className={`${styles.details} max-h-[80%] overflow-auto absolute bottom-12 left-4 z-30 w-[360px] max-w-[92%] rounded-[14px] p-4 backdrop-blur-2xl border shadow-2xl ${
                isLight
                  ? "bg-white/95 border-black/[0.1] text-[#111113]"
                  : "bg-panel/[0.96] border-white/[0.12] text-ink"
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
                        : selectedNews.status === "info"
                          ? dict.statusInfo
                          : dict.statusPending}
                  </span>
                  <span className="text-[11px] font-mono text-[color:var(--muted-2)]">
                    {selectedNews.timestamp_ms ? formatTimestamp(selectedNews.timestamp_ms) : "LIVE"}
                  </span>
                </div>
                <button
                  onClick={() => {
                    setSelectedNews(null);
                    setAiAutopsyText(null);
                  }}
                  className="text-[color:var(--muted-2)] hover:text-current text-xs px-1 cursor-pointer"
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
                    isLight ? "bg-[#F2F2F5] border-black/[0.05]" : "bg-panel border-white/[0.05]"
                  }`}
                >
                  <div className="text-[10px] text-[color:var(--muted-2)]">{dict.candleMove}</div>
                  <div
                    className={`text-[12.5px] font-semibold font-mono tabular-nums ${
                      selectedNews.move_pct >= 0
                        ? "text-[color:var(--up)]"
                        : "text-[color:var(--down)]"
                    }`}
                  >
                    {selectedNews.move_pct >= 0 ? "+" : ""}
                    {selectedNews.move_pct.toFixed(2)}%
                  </div>
                </div>
                <div
                  className={`rounded-[9px] p-2 border ${
                    isLight ? "bg-[#F2F2F5] border-black/[0.05]" : "bg-panel border-white/[0.05]"
                  }`}
                >
                  <div className="text-[10px] text-[color:var(--muted-2)]">{dict.threshold5m}</div>
                  <div className="text-[12.5px] font-semibold font-mono tabular-nums">
                    {selectedNews.threshold_pct.toFixed(2)}%
                  </div>
                </div>
                <div
                  className={`rounded-[9px] p-2 border ${
                    isLight ? "bg-[#F2F2F5] border-black/[0.05]" : "bg-panel border-white/[0.05]"
                  }`}
                >
                  <div className="text-[10px] text-[color:var(--muted-2)]">{dict.aiScore}</div>
                  <div className="text-[12.5px] font-semibold font-mono tabular-nums text-[#648FFF]">
                    {selectedNews.score}/100
                  </div>
                </div>
              </div>

              <p
                className={`text-[11.5px] leading-relaxed mb-3 ${
                  isLight ? "text-[#6E6E73]" : "text-ink-2"
                }`}
              >
                {aiAutopsyText || (lang === "tr" ? selectedNews.reasoning_tr : selectedNews.reasoning_en)}
              </p>

              <button
                onClick={handleAskDeepSeek}
                disabled={
                  aiAutopsyLoading ||
                  selectedNews.candle_index === null ||
                  !primaryModel.isLive ||
                  selectedNews.source === "Demo"
                }
                className={`w-full py-2 rounded-[9px] text-[12px] font-semibold flex items-center justify-center gap-1.5 transition cursor-pointer disabled:opacity-50 border ${
                  isLight
                    ? "bg-[#1D1D1F] border-black/[0.1] text-white hover:opacity-90"
                    : "bg-[#26262B] border-white/[0.10] text-ink hover:bg-[#2D2D33]"
                }`}
              >
                <Sparkles className="w-3.5 h-3.5 text-[#8AB4D8]" />
                {aiAutopsyLoading ? dict.analyzingAi : dict.askDeepSeek}
              </button>
            </div>
          )}

          {/* macOS Matte Price Alert Sheet */}
          {alertDraft && (
            <div className="absolute inset-0 z-40 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4 overflow-auto [&>div]:my-auto">
              <div
                className={`w-full max-w-[350px] rounded-[14px] border p-5 shadow-2xl space-y-3.5 backdrop-blur-2xl ${
                  isLight
                    ? "bg-white border-black/[0.1] text-[#111113]"
                    : "bg-panel/[0.96] border-white/[0.12] text-ink"
                }`}
              >
                <div className="flex items-center justify-between">
                  <h3 className="text-[14px] font-semibold tracking-tight flex items-center gap-2">
                    <Bell className="w-4 h-4 text-[#D69A3A]" />
                    {dict.alertModalTitle} · {alertDraft.symbol}
                  </h3>
                  <button
                    onClick={() => setAlertDraft(null)}
                    className="text-[color:var(--muted-2)] hover:text-current text-xs cursor-pointer"
                  >
                    ✕
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label className="text-[11px] text-[color:var(--muted-2)] block mb-1">{dict.alertPriceLbl}</label>
                    <input
                      type="number"
                      step={alertStep}
                      value={alertDraft.price}
                      onChange={(e) => setAlertDraft({ ...alertDraft, price: Number(e.target.value) })}
                      className={`w-full px-3 py-2 rounded-[8px] border text-[13px] font-mono ${
                        isLight
                          ? "bg-white border-black/[0.09] text-[#1D1D1F]"
                          : "bg-[#111113] border-white/[0.08] text-ink"
                      }`}
                    />
                  </div>
                  <div>
                    <label className="text-[11px] text-[color:var(--muted-2)] block mb-1">{dict.alertConditionLbl}</label>
                    <select
                      value={alertDraft.kind}
                      onChange={(e) =>
                        setAlertDraft({ ...alertDraft, kind: e.target.value as "above" | "below" })
                      }
                      className={`w-full px-2.5 py-2 rounded-[8px] border text-[12px] ${
                        isLight
                          ? "bg-white border-black/[0.09] text-[#1D1D1F]"
                          : "bg-[#111113] border-white/[0.08] text-ink"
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
                  className={`w-full px-3 py-2 rounded-[8px] border text-[12px] placeholder:text-[color:var(--muted-2)] ${
                    isLight
                      ? "bg-white border-black/[0.09] text-[#1D1D1F]"
                      : "bg-[#111113] border-white/[0.08] text-ink"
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
                    disabled={!canSaveAlert}
                    onClick={handleCreateAlert}
                    className={`px-4 py-2 rounded-[8px] text-[12px] font-semibold cursor-pointer border ${
                      isLight
                        ? "bg-[#111113] border-transparent text-white hover:opacity-90"
                        : "bg-[#F5F5F7] border-transparent text-black hover:opacity-90"
                    }`}
                  >
                    {alertDraft.preview
                      ? tr
                        ? "Demo · Kayıt kapalı"
                        : "Demo · Saving disabled"
                      : dict.alertSubmit}
                  </button>
                </div>
              </div>
            </div>
          )}

          <div className={styles.footer}>
            <span title={tr ? "Son mum başlangıcı" : "Last candle open time"}>
              <Clock3 size={13} />
              <time suppressHydrationWarning>{lastBar ? formatTimestamp(lastBar.timestamp, timeframe) : "—"} UTC</time>
            </span>
            <span>
              ATR <b>{formatPrice(primaryModel.atr, primaryModel.decimals)}</b>
            </span>
            {splitMode !== "single" ? (
              <span>{dict.syncedCrosshair}</span>
            ) : (
              <>
                <span>
                  {dict.confluenceLbl} <b>{primaryModel.confluenceZones.length}</b>
                </span>
                <span>
                  {dict.matchedCandlesLbl} <b>{primaryModel.matchedNews.length}</b>
                </span>
              </>
            )}
            <button title={dict.focusMode} onClick={toggleFocusMode}>
              <kbd>F</kbd>
              {dict.focusMode}
            </button>
          </div>
        </section>
        {newsOpen && (
          <NewsIntelSidebar
            symbol={symbol}
            registry={registry}
            model={primaryModel}
            lang={lang}
            theme={theme}
            newsColors={newsColors}
            toggleColors={() => setNewsColors((v) => !v)}
            scope={newsScope}
            subFilter={newsSubFilter}
            layers={visibleLayers}
            onLayer={(key) => changeLayer(key, !visibleLayers[key])}
            selectedNewsId={selectedNews?.id ?? null}
            hoveredNewsId={hoveredNewsId}
            ask={handleAskDeepSeek}
            analysis={aiAutopsyText}
            busy={aiAutopsyLoading}
            onClearNews={() => {
              setSelectedNews(null);
              setHoveredNewsId(null);
              setAiAutopsyText(null);
            }}
            onChangeScope={setNewsScope}
            onChangeSubFilter={setNewsSubFilter}
            onHoverNews={setHoveredNewsId}
            onClose={() => {
              setHoveredNewsId(null);
              setNewsOpen(false);
            }}
            onFocusNews={(item) => {
              handleFocusNews(item);
              if (isMobileViewport) setNewsOpen(false);
            }}
            onSwitchSymbol={(target) => {
              changeSymbol(target);
              if (isMobileViewport) setNewsOpen(false);
            }}
            onScrollList={recomputeTether}
          />
        )}
      </div>
    </div>
  );
}
