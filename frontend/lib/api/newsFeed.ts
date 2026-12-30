/** Çok kaynaklı haber beslemesi istemcisi (`/api/newsfeed/*`). Haber yön sinyali değildir: HB-01 olay çalışması. */
import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { isNativePlatform } from "@/lib/mobile/nativeBridge";
import { getApiBase } from "./base";
import { IMPORTANCE_LEVELS, type NewsImportance } from "./newsReactions";

const API = getApiBase();
const LATEST_LIMIT = 150;
const MIN_RELEVANCE = 50;
const MAX_LIVE_ITEMS = 300;
const SOURCES_REFETCH_MS = 30_000;
const STATUS_REFETCH_MS = 15_000;
const SSE_RETRY_MS = 5_000;
const NATIVE_POLL_MS = 15_000;

export type NewsUrgency = "breaking" | "high" | "medium" | "low";

export interface NewsStory {
  id: string;
  headline: string;
  url: string;
  first_seen_at: string;
  first_source: string;
  first_source_name: string;
  tier: string;
  event_type: string;
  symbols: string[];
  urgency: NewsUrgency;
  relevance: number;
  /** Eski backend sürümünde yoktur. */
  importance?: NewsImportance;
  importance_reason?: string;
  confirmation: "official" | "reported" | "unconfirmed";
  is_opinion: boolean;
  n_sources: number;
  sources: string[];
  published_at: string | null;
  seeded?: boolean;
  display_at: string;
}

export interface SourceScore {
  id: string;
  name: string;
  tier: string;
  kind: string;
  repo: string;
  unofficial: boolean;
  races: number;
  first_count: number;
  first_rate: number | null;
  lag_raw_p50_s: number | null;
  lag_raw_p95_s: number | null;
  lag_adj_p50_s: number | null;
  publish_lag_p50_s: number | null;
  polls: number;
  errors: number;
  items_new: number;
  error_rate: number | null;
  fetch_p50_ms: number | null;
  last_ok_ago_s: number | null;
  last_item_ago_s: number | null;
  last_error: string | null;
  interval_s: number | null;
}

export interface InactiveSource {
  id: string;
  name: string;
  reason: string;
  repo: string;
}

export interface NewsFeedStatus {
  running: boolean;
  uptime_s: number;
  sources_total: number;
  sources_alive: number;
  adaptive: boolean;
  stories_in_buffer: number;
  in_release_window: boolean;
  ingest_p50_ms: number | null;
  subscribers: number;
  /** Telegram anlık bağlantısı; eski backend sürümünde yoktur. */
  telegram_push?: {
    configured: boolean;
    state: string;
    channels: string[];
    missing_channels: string[];
    messages: number;
    last_message_ago_s: number | null;
    publish_lag_p50_s: number | null;
  };
  /** Yanıt vermeyen ya da günlerdir yayın yapmayan kaynaklar. */
  silent_sources?: { id: string; name: string; reason: string }[];
}

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API}${path}`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return (await res.json()) as T;
}

export function useNewsSources() {
  return useQuery({
    queryKey: ["newsfeed", "sources"],
    queryFn: () => getJson<{ sources: SourceScore[]; inactive: InactiveSource[] }>("/api/newsfeed/sources"),
    refetchInterval: SOURCES_REFETCH_MS,
  });
}

export function useNewsStatus() {
  return useQuery({
    queryKey: ["newsfeed", "status"],
    queryFn: () => getJson<NewsFeedStatus>("/api/newsfeed/status"),
    refetchInterval: STATUS_REFETCH_MS,
  });
}

export interface RepoScore {
  repo: string;
  url: string;
  lisans: string;
  son_kod_gun: number;
  arsiv: boolean;
  puan: number;
  karar: string;
  karar_tr: string;
  rol: string;
  kullanim: string;
  kar_kaniti: string;
  kanit_sinifi: string;
}

export function useRepoScorecard() {
  return useQuery({
    queryKey: ["newsfeed", "repo-scorecard"],
    queryFn: () => getJson<{ uretim: string | null; repolar: RepoScore[] }>("/api/newsfeed/repo-scorecard"),
  });
}

interface StreamEvent {
  type: "story" | "story_update";
  story?: NewsStory;
  id?: string;
  n_sources?: number;
  sources?: string[];
}

const atLeast = (s: NewsStory, min: NewsImportance) =>
  !s.importance || IMPORTANCE_LEVELS.indexOf(s.importance) <= IMPORTANCE_LEVELS.indexOf(min);

/**
 * İlk listeyi REST'ten alır, sonra SSE ile canlı tutar; bağlantı koparsa yeniden bağlanır.
 * Telefon uygulamasında sunucu SSE'ye izin vermez (CORS, EventSource yerel ağ katmanından geçemez);
 * orada liste, uygulama ekrandayken düzenli olarak yeniden alınır.
 */
export function useNewsStream(symbol: string | null, minImportance: NewsImportance) {
  const [items, setItems] = useState<NewsStory[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [live, setLive] = useState(false);
  const filter = useRef({ symbol, minImportance });
  filter.current = { symbol, minImportance };

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    const query = new URLSearchParams({ limit: String(LATEST_LIMIT), min_importance: minImportance });
    if (symbol) query.set("symbol", symbol);
    getJson<{ items: NewsStory[] }>(`/api/newsfeed/latest?${query}`)
      .then((d) => {
        if (cancelled) return;
        setItems(d.items.filter((s) => atLeast(s, minImportance)));
        setError(null);
      })
      .catch((e: Error) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [symbol, minImportance]);

  useEffect(() => {
    if (!isNativePlatform()) return;
    let cancelled = false;
    const refresh = () => {
      if (document.visibilityState !== "visible") return;
      const query = new URLSearchParams({ limit: String(LATEST_LIMIT), min_importance: minImportance });
      if (symbol) query.set("symbol", symbol);
      getJson<{ items: NewsStory[] }>(`/api/newsfeed/latest?${query}`)
        .then((d) => {
          if (cancelled) return;
          setItems(d.items.filter((s) => atLeast(s, minImportance)));
          setError(null);
          setLive(true);
        })
        .catch(() => !cancelled && setLive(false));
    };
    refresh();
    const timer = setInterval(refresh, NATIVE_POLL_MS);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      cancelled = true;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [symbol, minImportance]);

  useEffect(() => {
    if (isNativePlatform()) return;
    let source: EventSource | null = null;
    let retry: ReturnType<typeof setTimeout> | undefined;
    let closed = false;
    const connect = () => {
      source = new EventSource(`${API}/api/newsfeed/stream`);
      source.onopen = () => setLive(true);
      source.onerror = () => {
        setLive(false);
        source?.close();
        if (!closed) retry = setTimeout(connect, SSE_RETRY_MS);
      };
      source.onmessage = (msg) => {
        const ev = JSON.parse(msg.data) as StreamEvent;
        const f = filter.current;
        const visible = (s: NewsStory) => s.relevance >= MIN_RELEVANCE && atLeast(s, f.minImportance) && !s.is_opinion && (!f.symbol || s.symbols.includes(f.symbol));
        if (ev.type === "story" && ev.story) {
          const s = ev.story;
          if (!visible(s)) return;
          setItems((prev) => [s, ...prev.filter((p) => p.id !== s.id)].slice(0, MAX_LIVE_ITEMS));
        } else if (ev.type === "story_update" && ev.id) {
          // Yeni kaynak önemi yükseltebilir: o ana dek süzülen haber şimdi listeye girer
          const s = ev.story && visible(ev.story) ? ev.story : null;
          setItems((prev) => prev.some((p) => p.id === ev.id)
            ? prev.map((p) => (p.id === ev.id ? { ...p, ...ev.story, n_sources: ev.n_sources ?? p.n_sources, sources: ev.sources ?? p.sources } : p))
            : s ? [s, ...prev].sort((a, b) => Date.parse(b.display_at) - Date.parse(a.display_at)).slice(0, MAX_LIVE_ITEMS) : prev);
        }
      };
    };
    connect();
    return () => {
      closed = true;
      if (retry) clearTimeout(retry);
      source?.close();
    };
  }, []);

  return { items, loading, error, live };
}
