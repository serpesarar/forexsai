"use client";

import { ChevronRight, Search, Star } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { formatPrice } from "@/components/aether/chartMath";
import { matchSymbolCategory, type SymbolCategoryKey } from "@/components/aether/SymbolPickerPopover";
import type { CanonicalSymbol, SymbolRegistryItem } from "@/components/aether/types";
import { useNeuralLocale } from "@/components/neural/i18n";
import { Change } from "@/components/ui/Change";
import { Sparkline } from "@/components/ui/Sparkline";
import { StateMessage } from "@/components/ui/PageShell";
import { marketName, signalSlug } from "@/lib/market/names";
import type { HomeQuote } from "./useHomeMarkets";

const GROUPS: { key: SymbolCategoryKey; tr: string; en: string }[] = [
  { key: "index", tr: "Borsalar", en: "Stock indices" },
  { key: "commodity", tr: "Altın, gümüş ve petrol", en: "Gold, silver and oil" },
  { key: "fx", tr: "Döviz", en: "Currencies" },
  { key: "crypto", tr: "Kripto", en: "Crypto" },
];

/** Tüm piyasalar, günlük hayattaki gruplarıyla. Yıldız takip listesine ekler, satır grafiği açar. */
export function MarketsView({ registry, quotes, favorites, onToggleFavorite, onOpen, failed }: {
  registry: SymbolRegistryItem[];
  quotes: Record<string, HomeQuote>;
  favorites: CanonicalSymbol[];
  onToggleFavorite: (symbol: CanonicalSymbol) => void;
  onOpen: (symbol: CanonicalSymbol) => void;
  failed: boolean;
}) {
  const { locale, L } = useNeuralLocale();
  const tr = locale === "tr";
  const [query, setQuery] = useState("");

  const found = useMemo(() => {
    const q = query.trim().toLocaleLowerCase(locale);
    if (!q) return registry;
    return registry.filter((i) =>
      [marketName(i.symbol, true), marketName(i.symbol, false), i.symbol, i.full_name, ...(i.news_aliases ?? [])].join(" ").toLocaleLowerCase(locale).includes(q),
    );
  }, [registry, query, locale]);

  return (
    <>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-[15px] text-ink-2">{L("Yıldıza basınca takip listene eklenir.", "Tap a star to add it to your watchlist.")}</p>
        <label className="flex h-12 items-center gap-3 rounded-full bg-well px-5 focus-within:outline focus-within:outline-[3px] focus-within:outline-brand sm:w-80">
          <Search size={18} className="shrink-0 text-ink-2" aria-hidden />
          <span className="sr-only">{L("Piyasa ara", "Search markets")}</span>
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={L("Altın, euro, bitcoin…", "Gold, euro, bitcoin…")} className="w-full bg-transparent text-base text-ink !outline-none placeholder:text-ink-3" />
        </label>
      </div>

      {failed && <p role="status" className="mt-4 rounded-2xl bg-raised px-4 py-3 text-[15px]">{L("Fiyatlara şu an ulaşamıyoruz. Bağlantı gelince kendiliğinden yenilenecek.", "We can't reach prices right now. They'll refresh on their own once the connection is back.")}</p>}
      {found.length === 0 && <div className="mt-6"><StateMessage mood="curious">{L(`“${query}” için bir piyasa bulamadık.`, `We couldn't find a market for “${query}”.`)}</StateMessage></div>}

      <div className="mt-6 grid gap-x-6 gap-y-8 lg:grid-cols-2">
        {GROUPS.map((g) => {
          const items = found.filter((i) => matchSymbolCategory(i, g.key, favorites));
          if (!items.length) return null;
          return (
            <section key={g.key} aria-label={L(g.tr, g.en)}>
              <h2 className="mb-2 px-3 font-display !text-xl font-bold">{L(g.tr, g.en)}</h2>
              <ul className="rounded-3xl bg-panel p-2">
                {items.map((item) => {
                  const q = quotes[item.symbol];
                  const name = marketName(item.symbol, tr, item.full_name);
                  const fav = favorites.includes(item.symbol);
                  const slug = signalSlug(item.symbol);
                  return (
                    <li key={item.symbol} className="flex items-center gap-1 rounded-2xl hover:bg-raised">
                      <button
                        type="button"
                        aria-pressed={fav}
                        aria-label={L(`${name} takip listemde`, `${name} in my watchlist`)}
                        onClick={() => onToggleFavorite(item.symbol)}
                        className={`flex h-12 w-11 shrink-0 items-center justify-center rounded-2xl ${fav ? "text-warn" : "text-ink-3 hover:text-ink"}`}
                      >
                        <Star size={20} fill={fav ? "currentColor" : "none"} aria-hidden />
                      </button>
                      <button type="button" onClick={() => onOpen(item.symbol)} className="flex min-h-[60px] min-w-0 flex-1 items-center gap-3 rounded-2xl py-2 pr-3 text-left">
                        <span className="min-w-0 flex-1 truncate text-base font-medium">{name}</span>
                        {q?.spark && <Sparkline values={q.spark} up={(q.change_pct ?? 0) >= 0} className="hidden h-6 w-20 shrink-0 sm:block" />}
                        <span className="shrink-0 text-right">
                          <span className="block text-base font-semibold tabular-nums">{q?.price ? formatPrice(q.price, item.decimals) : "—"}</span>
                          {typeof q?.change_pct === "number" && <Change value={q.change_pct} className="text-sm" />}
                        </span>
                      </button>
                      {slug && (
                        <Link href={`/neural/${slug}`} aria-label={L(`${name} hakkında modellerin görüşü`, `What the models say about ${name}`)} title={L("Modellerin görüşü", "Model opinions")} className="flex h-12 w-10 shrink-0 items-center justify-center rounded-2xl text-ink-3 hover:text-ink">
                          <ChevronRight size={20} aria-hidden />
                        </Link>
                      )}
                    </li>
                  );
                })}
              </ul>
            </section>
          );
        })}
      </div>
    </>
  );
}
