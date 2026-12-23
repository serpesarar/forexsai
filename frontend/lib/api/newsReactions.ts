/** Haber–mum eşleştirmesi (`/api/newsfeed/reactions/{symbol}`): önem + ölçülmüş tepki. Yön ya da neden iddiası içermez. */
import { useQuery } from "@tanstack/react-query";

import { buildApiUrl } from "./base";
import { normalizeCandles } from "@/lib/chart/normalizeCandles";

const REFRESH_MS = 60_000;

export const IMPORTANCE_LEVELS = ["critical", "high", "medium", "low"] as const;
export type NewsImportance = (typeof IMPORTANCE_LEVELS)[number];
export type ReactionVerdict = "strong" | "elevated" | "reversed" | "priced_in" | "weak" | "unlinked" | "usual";

export interface ReactionWindow {
  move_pct: number;
  /** Aynı saatin olağan (medyan) hareketinin katı. */
  ratio: number;
  /** Olağan dağılımdaki yüzdelik, 0-1. */
  pct: number;
}

export interface NewsReaction {
  status: "measured" | "pending" | "closed" | "no_baseline";
  verdict?: ReactionVerdict;
  note?: string;
  explanation?: string;
  windows?: Partial<Record<"5" | "15" | "60", ReactionWindow>>;
  pre?: ReactionWindow | null;
  expected_ratio?: number;
  expected_n?: number;
}

export interface NewsEvent {
  id: string;
  /** Epoch saniye (UTC): haberin piyasaya düştüğü an. */
  ts: number;
  headline: string;
  url: string;
  event_type: string;
  source: string;
  n_sources: number;
  importance: NewsImportance;
  importance_reason: string;
  kind: string;
  kind_label: string;
  scheduled: boolean;
  also: { id: string; headline: string; url: string; source: string; ts: number }[];
  n_headlines: number;
  reaction: NewsReaction;
  surprise: string | null;
  /** ±15 dakikadaki başka önemli olay sayısı: pay ayrılamaz. */
  overlap: number;
}

export interface NewsReactions {
  symbol: string;
  hours: number;
  total: number;
  truncated: boolean;
  last_bar_at: string;
  events: NewsEvent[];
}

export interface ImpactCandle {
  /** Epoch saniye (UTC). */
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
}

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(buildApiUrl(path));
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return (await res.json()) as T;
}

export function useNewsReactions(symbol: string, hours: number, minImportance: NewsImportance) {
  return useQuery({
    queryKey: ["newsfeed", "reactions", symbol, hours, minImportance],
    queryFn: () => getJson<NewsReactions>(`/api/newsfeed/reactions/${encodeURIComponent(symbol)}?hours=${hours}&min_importance=${minImportance}`),
    refetchInterval: REFRESH_MS,
    retry: 1,
  });
}

export function useImpactCandles(symbol: string, timeframe: string, limit: number) {
  return useQuery({
    queryKey: ["impact-candles", symbol, timeframe, limit],
    queryFn: async (): Promise<ImpactCandle[]> => {
      const body = await getJson<{ data: { timestamp: number; open: number; high: number; low: number; close: number }[] }>(
        `/api/data/ohlcv?symbol=${encodeURIComponent(symbol)}&timeframe=${timeframe}&limit=${limit}`);
      // Günlük barların damgası yaz/kış saatine göre kayar; yuvarlanırsa komşu güne düşebilir
      const rows = timeframe === "1d" ? [...body.data].sort((a, b) => a.timestamp - b.timestamp) : normalizeCandles(body.data, timeframe);
      return rows.map((c) => ({ time: Math.floor(c.timestamp / 1000), open: c.open, high: c.high, low: c.low, close: c.close }));
    },
    refetchInterval: REFRESH_MS,
    retry: 1,
  });
}
