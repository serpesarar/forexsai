"use client";

import { feedback, useOverlayFeedback } from "@/lib/feedback";
import { mergeCoreChange, useCoreQuotes } from "@/lib/api/market";
import React, { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { getLiveQuote, subscribeLivePrice } from "@/lib/livePrices";
import { useQuery } from "@tanstack/react-query";
import {
  Bell,
  Camera,
  ChevronDown,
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
import { Logo } from "@/components/layout/Logo";
import { Mascot } from "@/components/feedback/Mascot";
import { SaiLoader } from "@/components/feedback/SaiLoader";
import { Change } from "@/components/ui/Change";
import { marketName, timeframeLabel } from "@/lib/market/names";
import { CHART_TYPES, LayersPanel, Popover, type PresetKey } from "./StudioControls";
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

const LIVE_PRICE_MAX_GAP = 0.05;
const NO_BARS: never[] = [];

/** Başlıktaki fiyat. Kendi başına tazelenir, koca ekranı her fiyatta yeniden çizdirmez. */
function LivePrice({ symbol, fallback, decimals }: { symbol: string; fallback: number; decimals: number }) {
  const live = useSyncExternalStore(
    useCallback((fn: () => void) => subscribeLivePrice(symbol, fn), [symbol]),
    () => getLiveQuote(symbol)?.price ?? null,
    () => null,
  );
  const usable = live !== null && fallback > 0 && Math.abs(live / fallback - 1) < LIVE_PRICE_MAX_GAP;
  return <>{formatPrice(usable ? live : fallback, decimals)}</>;
}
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

// İlk açılışta yalnız fiyat, destek-direnç, olası aralık ve haberler görünür; gerisi göstergeler panelinde bekler.
const CALM_LAYERS: LayerState = {
  ...DEFAULT_LAYERS,
  smc_ob: false,
  smc_struct: false,
  harmonic: false,
  hist_sr: false,
  profile_gex: false,
  confluence: false,
};
const MOBILE_MAX_WIDTH = 960;
const isMobileWidth = () => typeof window !== "undefined" && window.innerWidth <= MOBILE_MAX_WIDTH;

const PRESETS: Record<PresetKey, { chartType?: ChartType; layers: LayerState }> = {
  calm: { chartType: "candles", layers: CALM_LAYERS },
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
          <SaiLoader size={64} />
          <span>{tr ? "Fiyatlar geliyor" : "Getting prices"}</span>
        </>
      ) : (
        <>
          <Mascot size={64} mood="worried" />
          <span>{tr ? "Bu piyasanın fiyatlarına ulaşamadık." : "We couldn't reach prices for this market."}</span>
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

  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [symbol, setSymbol] = useState<CanonicalSymbol>(externalSymbol ?? "NDX.INDX");
  const [timeframe, setTimeframe] = useState<AetherTimeframe>(externalTimeframe ?? "1h");
  const [isMobileViewport, setIsMobileViewport] = useState(false);
  const [chartType, setChartType] = useState<ChartType>("candles");
  const [layers, setLayers] = useState<LayerState>(CALM_LAYERS);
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
  const [layersOpen, setLayersOpen] = useState(false);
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
    setNewsOpen(false);
    setLayersOpen(false);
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
      } else if (layersOpen) {
        ev.preventDefault();
        setLayersOpen(false);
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

  const primarySwitching = Boolean(primaryFetching && !primaryBundle && lastLiveModelRef.current?.symbol === symbol);

  // Until real candles arrive the model holds generated placeholder bars. A trader must never read those
  // as prices, so the chart and the quote stay covered.
  const primaryNoData = !primarySwitching && !hasRealCandles(primaryBundle);
  const secondaryNoData =
    splitMode !== "single" &&
    !hasRealCandles(secondaryBundle) &&
    !(secondaryFetching && !secondaryBundle && lastLiveSecondaryRef.current?.symbol === secondarySymbol);

  const primaryModel = useMemo(() => {
    // Zaman dilimi değişirken son grafik ekranda kalır. Piyasa değişirken kalmaz: yeni adın altında eski fiyat görünürdü.
    if (primaryFetching && !primaryBundle && lastLiveModelRef.current?.symbol === symbol) {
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
    if (secondaryFetching && !secondaryBundle && lastLiveSecondaryRef.current?.symbol === secondarySymbol) {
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

  // Göstergeler ve haberler aynı yeri kullanır; biri açılınca öteki kapanır.
  const showPanel = useCallback((next: "layers" | "news" | null) => {
    setLayersOpen(next === "layers");
    setNewsOpen(next === "news");
  }, []);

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
        } else if (layersOpen) {
          setLayersOpen(false);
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
        toggleFullscreen();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggleFullscreen, embedded, panorama, selectedNews, newsOpen, layersOpen, isFullscreen, exitFullscreen]);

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
    const cv = primaryCanvasRef.current?.snapshot();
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
  // Mumlar yalnız kapananlardır; başlık ve fiyat etiketi sitenin geri kalanıyla aynı canlı fiyatı gösterir.
  // Son kapanıştan çok uzak bir fiyat başka bir kaynağın eski verisidir, kullanılmaz.
  const quoted = coreQuotes?.[symbol]?.price ?? liveQuotes[symbol]?.price;
  const livePrice = primaryModel.isLive && quoted && lastBar && Math.abs(quoted / lastBar.close - 1) < LIVE_PRICE_MAX_GAP ? quoted : null;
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
      {timeframeLabel(tf, tr)}
    </button>
  ));
  const layerCount = Object.values(layers).filter(Boolean).length;
  const name = marketName(symbol, tr, instrument.full_name);

  const layersPanel = layersOpen && (
    <LayersPanel
      lang={lang}
      layers={layers}
      model={primaryModel}
      activePreset={activePreset}
      solo={solo}
      setSolo={setSolo}
      channelSpan={channelSpan}
      setChannelSpan={setChannelSpan}
      channelExtend={channelExtend}
      setChannelExtend={setChannelExtend}
      onFitChannel={() => primaryCanvasRef.current?.fitChannel()}
      chartType={chartType}
      setChartType={(type) => {
        setChartType(type);
        setActivePreset(null);
      }}
      applyPreset={(id) => {
        const preset = PRESETS[id];
        if (preset.chartType) setChartType(preset.chartType);
        setActivePreset(id);
        setLayers(preset.layers);
        setSolo(null);
        hapticSelection().catch(() => {});
      }}
      clear={() => {
        setActivePreset(null);
        setLayers(emptyLayers);
        setSolo(null);
      }}
      toggle={(key) => changeLayer(key, !layers[key])}
      name={profileNameInput}
      setName={setProfileNameInput}
      profiles={savedProfiles}
      save={handleSaveProfile}
      remove={handleDeleteProfile}
      restore={(p) => {
        setChartType(p.chartType);
        setLayers({ ...DEFAULT_LAYERS, ...p.layers });
        setActivePreset(null);
        setSolo(null);
        showToast(dict.profileLoaded);
      }}
      onClose={() => setLayersOpen(false)}
    />
  );

  const symbolButton = (
    <SymbolPickerPopover
      registry={registry}
      activeSymbol={symbol}
      onSelect={changeSymbol}
      quotes={liveQuotes}
      lang={lang}
      enableShortcut={!panorama}
      renderTrigger={(openPicker) => (
        <button
          type="button"
          className={styles.symbol}
          aria-label={`${name} · ${dict.allMarketsBtn} (${registry.length})`}
          title={`${dict.allMarketsBtn} (⌘K)`}
          onClick={openPicker}
        >
          <span className={styles.symbolName}>{name}</span>
          <ChevronDown size={18} aria-hidden className="shrink-0 text-ink-3" />
          <span className={styles.symbolPrice}>{primaryNoData ? "—" : <LivePrice symbol={symbol} fallback={livePrice ?? lastBar?.close ?? 0} decimals={primaryModel.decimals} />}</span>
          {!primaryNoData && priceChangePct !== null && <Change value={priceChangePct} className={styles.symbolChange} />}
        </button>
      )}
    />
  );
  const layersButton = (
    <button
      type="button"
      data-testid="layers-toggle"
      className={styles.tool}
      aria-expanded={layersOpen}
      aria-label={`${dict.toggleLayers} (${layerCount})`}
      onClick={() => showPanel(layersOpen ? null : "layers")}
    >
      <Layers3 size={18} aria-hidden />
      <span className={styles.label}>{dict.toggleLayers}</span>
      <span className={styles.badge}>{layerCount}</span>
    </button>
  );

  return (
    <div
      ref={studioRef}
      data-theme={theme}
      data-embedded={embedded ? "true" : "false"}
      data-fullscreen={isFullscreen ? "true" : "false"}
      data-aether-interactive="true"
      data-mobile={isMobileViewport ? "true" : "false"}
      className={`${styles.studio} relative flex flex-col ${
        embedded
          ? "!h-full w-full"
          : "h-[100dvh] w-full pt-[env(safe-area-inset-top)] pb-[calc(68px+env(safe-area-inset-bottom))] md:pb-[env(safe-area-inset-bottom)]"
      } ${landscapeCinema || isFullscreen ? "!pb-[env(safe-area-inset-bottom)]" : ""} overflow-hidden bg-panel text-ink`}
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

      {toastMsg && (
        <div
          role="status"
          className={`fixed left-1/2 z-50 max-w-[calc(100vw-32px)] -translate-x-1/2 rounded-full bg-ink px-5 py-3 text-[15px] font-medium text-canvas shadow-elev-3 ${
            landscapeCinema ? "bottom-5" : "bottom-[calc(84px+env(safe-area-inset-bottom))] md:bottom-8"
          }`}
        >
          {toastMsg}
        </div>
      )}

      {isFullscreen ? (
        <header className={styles.header} data-testid="aether-fullscreen-hud">
          {symbolButton}
          <div className={`${styles.timeframes} ${styles.desktopOnly}`} role="group" aria-label={tr ? "Zaman dilimi" : "Timeframe"}>
            {timeframeButtons}
          </div>
          <div className={styles.spacer} />
          {!isMobileViewport && layersButton}
          <button type="button" data-testid="exit-fullscreen-btn" className={styles.tool} aria-label={dict.exitFullscreenBtn} onClick={exitFullscreen}>
            <Minimize2 size={18} aria-hidden />
            <span className={styles.label}>{dict.exitFullscreenBtn}</span>
          </button>
        </header>
      ) : (
        <header className={styles.header}>
          {!embedded && <div className={styles.desktopOnly}><Logo /></div>}
          {symbolButton}
          <div className={`${styles.timeframes} ${styles.desktopOnly}`} role="group" aria-label={tr ? "Zaman dilimi" : "Timeframe"}>
            {timeframeButtons}
          </div>
          <div className={styles.spacer} />
          {!isMobileViewport && layersButton}
          <button type="button" className={styles.tool} aria-expanded={newsOpen} title={dict.newsBtn} aria-label={dict.newsBtn} onClick={() => showPanel(newsOpen ? null : "news")}>
            <Newspaper size={18} aria-hidden />
            <span className={styles.wide}>{dict.newsBtn}</span>
            {primaryModel.matchedNews.length > 0 && <span className={styles.badge}>{primaryModel.matchedNews.length}</span>}
          </button>
          <button type="button" className={styles.alert} aria-pressed={alertMode} title={dict.alertMode} aria-label={dict.alertMode} onClick={() => setAlertMode(!alertMode)}>
            <Bell size={18} aria-hidden />
            <span className={styles.label}>{dict.alertMode}</span>
          </button>
          <button type="button" data-testid="enter-fullscreen-btn" className={styles.tool} aria-label={dict.fullscreenBtn} title={`${dict.fullscreenBtn} (F)`} onClick={toggleFullscreen}>
            <Maximize2 size={18} aria-hidden />
          </button>
          <Popover title={tr ? "Diğer araçlar" : "More tools"}>
            <button type="button" aria-keyshortcuts="P" onClick={() => setPanorama(true)}>
              <PanoramaIcon />
              Panorama
            </button>
            <button type="button" aria-pressed={splitMode !== "single"} onClick={() => setSplitMode((m) => (m === "single" ? "mtf" : m === "mtf" ? "cross" : "single"))}>
              <Columns2 size={18} aria-hidden />
              {splitLabel}
            </button>
            <button type="button" onClick={handleExportPng}>
              {isMobileViewport ? <Share2 size={18} aria-hidden /> : <Camera size={18} aria-hidden />}
              {dict.shareChart}
            </button>
            <button type="button" onClick={() => setTheme(isLight ? "dark" : "light")}>
              {isLight ? <Moon size={18} aria-hidden /> : <Sun size={18} aria-hidden />}
              {isLight ? dict.themeMatteDark : dict.themeMatteLight}
            </button>
            {!embedded && (
              <button type="button" lang={tr ? "en" : "tr"} onClick={() => setStoreLocale(tr ? "en" : "tr")}>
                <Globe size={18} aria-hidden />
                {tr ? "English" : "Türkçe"}
              </button>
            )}
            <button type="button" aria-pressed={keepAwakeEnabled} onClick={handleToggleWakeLock}>
              <Eye size={18} aria-hidden />
              {keepAwakeEnabled ? dict.wakeLockOn : dict.wakeLockOff}
            </button>
            {isMobileViewport && (
              <button type="button" aria-pressed={landscapeCinema} onClick={handleToggleLandscape}>
                <Smartphone size={18} aria-hidden />
                {landscapeCinema ? dict.exitLandscape : dict.landscapeMode}
              </button>
            )}
          </Popover>
        </header>
      )}

      {isMobileViewport && (
        <div className={styles.mobileBar} data-testid="mobile-timeframe-bar">
          <div className={styles.timeframes} role="group" aria-label={tr ? "Zaman dilimi" : "Timeframe"}>
            {timeframeButtons}
          </div>
          {layersButton}
        </div>
      )}

      <div className={styles.workspace}>
        {isMobileViewport && (newsOpen || layersOpen) && (
          <button type="button" aria-label={dict.closeSheet} className={styles.shade} onClick={() => showPanel(null)} />
        )}
        <section className={styles.stage}>
          {solo && (
            <button className={styles.soloNotice} onClick={() => setSolo(null)}>
              {tr ? `Yalnız ${dict.layers[solo].name.toLocaleLowerCase("tr")}` : `Only ${dict.layers[solo].name.toLowerCase()}`} · {dict.soloOff} <X size={16} aria-hidden />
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
                : `grid-cols-1 grid-rows-2 lg:grid-rows-1 lg:grid-cols-2 divide-y divide-line/10 lg:divide-x lg:divide-y-0`
            }`}
          >
            <div className="relative min-h-0 min-w-0">
              {primarySwitching && <div className={styles.loadingBar} aria-hidden />}
              <AetherCanvas
                ref={primaryCanvasRef}
                model={primaryModel}
                liveSeed={primaryNoData || primarySwitching ? null : primaryBundle?.forming ?? NO_BARS}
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
                  liveSeed={secondaryNoData ? null : secondaryBundle?.forming ?? NO_BARS}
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

          {selectedNews && !newsOpen && (
            <div className="absolute bottom-14 left-4 z-30 max-h-[80%] w-[380px] max-w-[calc(100%-32px)] overflow-auto rounded-3xl bg-overlay p-5 shadow-elev-3">
              <div className="mb-2 flex items-center justify-between gap-2">
                <span className="text-sm text-ink-2">
                  <b className="font-semibold text-warn">
                    {{ permanent: dict.statusPermanent, confirmed: dict.statusConfirmed, info: dict.statusInfo, pending: dict.statusPending }[selectedNews.status]}
                  </b>
                  {selectedNews.timestamp_ms ? ` · ${formatTimestamp(selectedNews.timestamp_ms)}` : ""}
                </span>
                <button
                  type="button"
                  className={styles.tool}
                  aria-label={dict.closeSheet}
                  onClick={() => {
                    setSelectedNews(null);
                    setAiAutopsyText(null);
                  }}
                >
                  <X size={18} aria-hidden />
                </button>
              </div>
              <p className="text-lg font-semibold leading-snug">{tr ? selectedNews.headline_tr : selectedNews.headline_en}</p>
              <dl className="my-4 flex flex-wrap gap-x-6 gap-y-2 text-sm">
                <div>
                  <dt className="text-ink-2">{dict.candleMove}</dt>
                  <dd className="text-base"><Change value={selectedNews.move_pct} /></dd>
                </div>
                <div>
                  <dt className="text-ink-2">{dict.aiScore}</dt>
                  <dd className="text-base font-semibold">{selectedNews.score}/100</dd>
                </div>
              </dl>
              <p className="mb-4 text-[15px] leading-relaxed text-ink-2">{aiAutopsyText || (tr ? selectedNews.reasoning_tr : selectedNews.reasoning_en)}</p>
              <button
                type="button"
                onClick={handleAskDeepSeek}
                disabled={aiAutopsyLoading || selectedNews.candle_index === null || !primaryModel.isLive || selectedNews.source === "Demo"}
                className="flex h-11 w-full items-center justify-center gap-2 rounded-full bg-raised text-[15px] font-semibold hover:bg-panel"
              >
                <Sparkles size={17} aria-hidden />
                {aiAutopsyLoading ? dict.analyzingAi : dict.askDeepSeek}
              </button>
            </div>
          )}

          {alertDraft && (
            <div className="absolute inset-0 z-40 flex items-center justify-center overflow-auto bg-well/80 p-4" onPointerDown={(e) => e.target === e.currentTarget && setAlertDraft(null)}>
              <form
                role="dialog"
                aria-modal="true"
                aria-labelledby="alert-title"
                className="my-auto w-full max-w-[400px] space-y-4 rounded-3xl bg-overlay p-6 shadow-elev-3"
                onKeyDown={(e) => {
                  if (e.key === "Escape") setAlertDraft(null);
                }}
                onSubmit={(e) => {
                  e.preventDefault();
                  void handleCreateAlert();
                }}
              >
                <h2 id="alert-title" className="font-display !text-2xl font-bold">
                  {marketName(alertDraft.symbol, tr)} · {dict.alertModalTitle}
                </h2>
                <fieldset>
                  <legend className="mb-2 text-[15px] text-ink-2">{dict.alertConditionLbl}</legend>
                  <div className="grid grid-cols-2 gap-2">
                    {(["above", "below"] as const).map((kind) => (
                      <button
                        key={kind}
                        type="button"
                        aria-pressed={alertDraft.kind === kind}
                        onClick={() => setAlertDraft({ ...alertDraft, kind })}
                        className={`min-h-[48px] rounded-2xl px-3 text-[15px] ${alertDraft.kind === kind ? "bg-ink font-semibold text-canvas" : "bg-raised"}`}
                      >
                        {kind === "above" ? dict.alertConditionAbove : dict.alertConditionBelow}
                      </button>
                    ))}
                  </div>
                </fieldset>
                <label className="block text-[15px] text-ink-2">
                  {dict.alertPriceLbl}
                  <input
                    autoFocus
                    type="number"
                    inputMode="decimal"
                    step={alertStep}
                    value={alertDraft.price}
                    onChange={(e) => setAlertDraft({ ...alertDraft, price: Number(e.target.value) })}
                    className="mt-1 h-12 w-full rounded-2xl bg-well px-4 text-xl font-semibold tabular-nums text-ink"
                  />
                </label>
                <input
                  value={alertDraft.label}
                  aria-label={dict.alertNotePlaceholder}
                  onChange={(e) => setAlertDraft({ ...alertDraft, label: e.target.value })}
                  placeholder={dict.alertNotePlaceholder}
                  className="h-12 w-full rounded-2xl bg-well px-4 text-[15px] text-ink placeholder:text-ink-3"
                />
                {alertDraft.preview && <p className="text-[15px] text-ink-2">{tr ? "Şu an örnek veri gösteriliyor. Canlı fiyat gelince alarm kurabilirsin." : "Sample data is showing. You can set an alert once live prices arrive."}</p>}
                <div className="flex gap-2">
                  <button type="button" onClick={() => setAlertDraft(null)} className="h-12 flex-1 rounded-full bg-raised text-[15px] font-medium">
                    {dict.alertCancel}
                  </button>
                  <button type="submit" disabled={!canSaveAlert} className="h-12 flex-1 rounded-full bg-brand text-[15px] font-semibold text-canvas hover:bg-brand/90">
                    {dict.alertSubmit}
                  </button>
                </div>
              </form>
            </div>
          )}
        </section>
        {layersPanel}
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
