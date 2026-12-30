"use client";

import { ChevronRight, PanelLeftClose, PanelLeftOpen, Plus } from "lucide-react";
import Link from "next/link";
import { formatPrice } from "@/components/aether/chartMath";
import type { CanonicalSymbol, SymbolRegistryItem } from "@/components/aether/types";
import { useNeuralLocale } from "@/components/neural/i18n";
import { Change } from "@/components/ui/Change";
import { Sparkline } from "@/components/ui/Sparkline";
import { marketName, signalSlug } from "@/lib/market/names";
import type { HomeQuote } from "./useHomeMarkets";

/** Grafiğin solundaki takip listesi. Satıra basmak grafiği o piyasaya çevirir. */
export function Watchlist({ items, quotes, active, open, onOpenChange, onSelect, onBrowse }: {
  items: SymbolRegistryItem[];
  quotes: Record<string, HomeQuote>;
  active: CanonicalSymbol;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSelect: (symbol: CanonicalSymbol) => void;
  onBrowse: () => void;
}) {
  const { locale, L } = useNeuralLocale();
  const tr = locale === "tr";
  const slug = signalSlug(active);

  if (!open) {
    const label = L("Takip listesini aç", "Show watchlist");
    return (
      <button type="button" onClick={() => onOpenChange(true)} aria-label={label} title={label} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-panel text-ink-2 hover:bg-raised hover:text-ink">
        <PanelLeftOpen size={20} aria-hidden />
      </button>
    );
  }

  const hide = L("Takip listesini gizle", "Hide watchlist");
  return (
    <aside aria-label={L("Takip listem", "My watchlist")} className="flex w-[272px] shrink-0 flex-col overflow-hidden rounded-3xl bg-panel p-2">
      <div className="flex items-center justify-between py-1 pl-3 pr-1">
        <h2 className="font-display text-lg font-bold">{L("Takip listem", "My watchlist")}</h2>
        <button type="button" onClick={() => onOpenChange(false)} aria-label={hide} title={hide} className="flex h-10 w-10 items-center justify-center rounded-full text-ink-3 hover:bg-raised hover:text-ink">
          <PanelLeftClose size={18} aria-hidden />
        </button>
      </div>

      <ul className="min-h-0 flex-1 overflow-y-auto">
        {items.map((item) => {
          const q = quotes[item.symbol];
          const selected = item.symbol === active;
          return (
            <li key={item.symbol}>
              <button
                type="button"
                aria-pressed={selected}
                onClick={() => onSelect(item.symbol)}
                className={`relative flex min-h-[64px] w-full items-center gap-3 rounded-2xl px-3 py-2 text-left transition-colors ${selected ? "bg-overlay" : "hover:bg-raised"}`}
              >
                <span className="min-w-0 flex-1">
                  <span className={`block truncate text-[15px] ${selected ? "font-bold" : "font-medium"}`}>{marketName(item.symbol, tr, item.full_name)}</span>
                  {q?.spark && <Sparkline values={q.spark} up={(q.change_pct ?? 0) >= 0} className="mt-1 h-5 w-20" />}
                </span>
                <span className="shrink-0 text-right">
                  <span className="block text-[15px] font-semibold tabular-nums">{q?.price ? formatPrice(q.price, item.decimals) : "—"}</span>
                  {typeof q?.change_pct === "number" && <Change value={q.change_pct} className="text-[13px]" />}
                </span>
              </button>
            </li>
          );
        })}
      </ul>

      <button type="button" onClick={onBrowse} className="mt-1 flex min-h-[44px] items-center gap-2 rounded-2xl px-3 text-[15px] font-medium text-ink-2 hover:bg-raised hover:text-ink">
        <Plus size={18} aria-hidden />
        {L("Listeyi düzenle", "Edit list")}
      </button>
      {slug && (
        <Link href={`/neural/${slug}`} className="mt-1 flex min-h-[56px] items-center gap-2 rounded-2xl bg-raised px-3 text-[15px] font-semibold hover:bg-overlay">
          <span className="flex-1">{L(`Modeller ${marketName(active, true)} için ne diyor?`, `What do the models say about ${marketName(active, false)}?`)}</span>
          <ChevronRight size={18} className="shrink-0 text-ink-2" aria-hidden />
        </Link>
      )}
    </aside>
  );
}
