"use client";

import { SlidersHorizontal } from "lucide-react";
import type { ReactNode } from "react";
import { formatPrice } from "@/components/aether/chartMath";
import type { CanonicalSymbol, SymbolRegistryItem } from "@/components/aether/types";
import { useNeuralLocale } from "@/components/neural/i18n";
import { Change } from "@/components/ui/Change";
import { Sparkline } from "@/components/ui/Sparkline";
import { marketName } from "@/lib/market/names";
import type { HomeQuote } from "./useHomeMarkets";

/** Grafiğin üstündeki piyasa şeridi. Karta basmak grafiği o piyasaya çevirir; 1–6 tuşları da aynı işi yapar. */
export function MarketRibbon({ items, quotes, active, onSelect, onBrowse, children }: {
  items: SymbolRegistryItem[];
  quotes: Record<string, HomeQuote>;
  active: CanonicalSymbol;
  onSelect: (symbol: CanonicalSymbol) => void;
  onBrowse: () => void;
  children?: ReactNode;
}) {
  const { locale, L } = useNeuralLocale();
  const tr = locale === "tr";
  return (
    <div className="flex items-stretch gap-3">
      {children}
      <ul aria-label={L("Takip listem", "My watchlist")} className="flex min-w-0 flex-1 gap-2 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
        {items.map((item) => {
          const q = quotes[item.symbol];
          const selected = item.symbol === active;
          return (
            <li key={item.symbol} className="min-w-[140px] max-w-[260px] flex-1">
              <button
                type="button"
                aria-pressed={selected}
                onClick={() => onSelect(item.symbol)}
                className={`relative h-[84px] w-full overflow-hidden rounded-2xl border px-3.5 py-2.5 text-left transition-colors ${
                  selected ? "border-brand/70 bg-gradient-to-b from-brand/[0.16] to-panel" : "border-line/[0.1] bg-panel hover:border-line/30 hover:bg-raised"
                }`}
              >
                {q?.spark && <Sparkline values={q.spark} up={(q.change_pct ?? 0) >= 0} className="absolute bottom-1.5 right-0 h-6 w-[42%] opacity-80" />}
                <span className={`relative block truncate text-[14px] ${selected ? "font-semibold text-ink" : "text-ink-2"}`}>{marketName(item.symbol, tr, item.full_name)}</span>
                <span className="relative mt-0.5 block text-[18px] font-semibold leading-6 tabular-nums">{q?.price ? formatPrice(q.price, item.decimals) : "—"}</span>
                {typeof q?.change_pct === "number" && <Change value={q.change_pct} className="relative text-[14px]" />}
              </button>
            </li>
          );
        })}
      </ul>
      <button type="button" onClick={onBrowse} aria-label={L("Listeyi düzenle", "Edit list")} title={L("Listeyi düzenle", "Edit list")} className="flex w-12 shrink-0 items-center justify-center rounded-2xl border border-line/[0.1] bg-panel text-ink-2 hover:border-line/30 hover:text-ink">
        <SlidersHorizontal size={19} aria-hidden />
      </button>
    </div>
  );
}
