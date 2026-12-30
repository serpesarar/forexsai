"use client";

import { useQuery } from "@tanstack/react-query";
import { DEFAULT_SYMBOL_REGISTRY } from "@/components/aether/chartMath";
import type { LiveQuoteEntry } from "@/components/aether/SymbolPickerPopover";
import type { SymbolRegistryItem } from "@/components/aether/types";
import { buildApiUrl } from "@/lib/api/base";
import { useCoreQuotes } from "@/lib/api/market";

export interface HomeQuote extends LiveQuoteEntry { spark?: number[] }

/** Canlı liste yarım gelirse eksik semboller varsayılan listeden tamamlanır. */
async function fetchRegistry(): Promise<SymbolRegistryItem[]> {
  const res = await fetch(buildApiUrl("/api/aether/symbols"));
  if (!res.ok) throw new Error(`symbols → HTTP ${res.status}`);
  const live: SymbolRegistryItem[] = (await res.json())?.symbols ?? [];
  const merged = new Map(DEFAULT_SYMBOL_REGISTRY.map((i) => [i.symbol.toUpperCase(), i]));
  for (const i of live) if (i?.symbol) merged.set(i.symbol.toUpperCase(), i);
  return Array.from(merged.values());
}

async function fetchBatch(): Promise<Record<string, LiveQuoteEntry>> {
  const res = await fetch(buildApiUrl("/api/aether/quotes"), { signal: AbortSignal.timeout(8000) });
  if (!res.ok) throw new Error(`quotes → HTTP ${res.status}`);
  return (await res.json())?.quotes ?? {};
}

export function useHomeMarkets() {
  const registry = useQuery({ queryKey: ["home", "symbols"], queryFn: fetchRegistry, staleTime: 10 * 60_000 });
  const batch = useQuery({ queryKey: ["home", "quotes"], queryFn: fetchBatch, refetchInterval: 25_000 });
  const core = useCoreQuotes();

  const quotes: Record<string, HomeQuote> = { ...batch.data };
  // Dört ana sembolün fiyatı ve günlük değişimi MT5 mumlarından gelir; toplu listeden daha güvenilirdir.
  for (const q of Object.values(core.data ?? {})) {
    quotes[q.code] = { ...quotes[q.code], price: q.price, change_pct: q.changePct ?? undefined, up: (q.changePct ?? 0) >= 0, decimals: 2, spark: q.spark };
  }
  return { registry: registry.data ?? DEFAULT_SYMBOL_REGISTRY, quotes, failed: batch.isError && core.isError };
}
