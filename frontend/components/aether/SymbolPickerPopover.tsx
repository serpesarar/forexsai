"use client";

import { useOverlayFeedback } from "@/lib/feedback";
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Search, Star, X } from "lucide-react";
import { AETHER_I18N, type AetherLang } from "./i18n";
import { Change } from "@/components/ui/Change";
import { marketName } from "@/lib/market/names";
import { formatPrice } from "./chartMath";
import type { CanonicalSymbol, SymbolRegistryItem } from "./types";

export const FAVORITES_STORAGE_KEY = "forexsai_favorite_symbols_v1";
export const DEFAULT_FAVORITE_SYMBOLS: CanonicalSymbol[] = [
  "NDX.INDX",
  "GDAXI.INDX",
  "XAUUSD",
  "USOIL.FOREX",
  "BTCUSD",
  "EURUSD",
];

const FAVORITES_EVENT = "forexsai:favorites-changed";

export interface LiveQuoteEntry {
  price?: number;
  change_pct?: number;
  up?: boolean;
  decimals?: number;
}

export function useFavoriteSymbols(): {
  favorites: CanonicalSymbol[];
  toggleFavorite: (symbol: CanonicalSymbol) => void;
  isFavorite: (symbol: CanonicalSymbol) => boolean;
} {
  const [favorites, setFavorites] = useState<CanonicalSymbol[]>(DEFAULT_FAVORITE_SYMBOLS);

  useEffect(() => {
    const read = () => {
      try {
        const raw = localStorage.getItem(FAVORITES_STORAGE_KEY);
        if (raw) {
          const parsed = JSON.parse(raw);
          if (Array.isArray(parsed) && parsed.length > 0) {
            setFavorites(parsed.filter((s) => typeof s === "string"));
          }
        }
      } catch {
        // ignore storage errors
      }
    };
    read();
    window.addEventListener(FAVORITES_EVENT, read);
    window.addEventListener("storage", read);
    return () => {
      window.removeEventListener(FAVORITES_EVENT, read);
      window.removeEventListener("storage", read);
    };
  }, []);

  const toggleFavorite = useCallback((symbol: CanonicalSymbol) => {
    setFavorites((prev) => {
      const exists = prev.includes(symbol);
      // Always keep at least 1 favorite pinned
      if (exists && prev.length <= 1) return prev;
      const next = exists ? prev.filter((s) => s !== symbol) : [...prev, symbol];
      try {
        localStorage.setItem(FAVORITES_STORAGE_KEY, JSON.stringify(next));
        window.dispatchEvent(new Event(FAVORITES_EVENT));
      } catch {
        // ignore
      }
      return next;
    });
  }, []);

  const isFavorite = useCallback((symbol: CanonicalSymbol) => favorites.includes(symbol), [favorites]);

  return { favorites, toggleFavorite, isFavorite };
}

export type SymbolCategoryKey = "all" | "favorites" | "index" | "fx" | "crypto" | "commodity";

export function matchSymbolCategory(item: SymbolRegistryItem, cat: SymbolCategoryKey, favorites: string[]): boolean {
  if (cat === "all") return true;
  if (cat === "favorites") return favorites.includes(item.symbol);
  if (cat === "index") return item.asset_class === "index";
  if (cat === "fx") return item.asset_class === "fx" || item.asset_class === "jpy_fx";
  if (cat === "crypto") return item.asset_class === "crypto";
  if (cat === "commodity") return item.asset_class === "metal" || item.asset_class === "energy";
  return true;
}

export interface SymbolPickerPopoverProps {
  registry: SymbolRegistryItem[];
  activeSymbol: CanonicalSymbol;
  onSelect: (symbol: CanonicalSymbol) => void;
  quotes?: Record<string, LiveQuoteEntry>;
  lang: AetherLang;
  enableShortcut?: boolean;
  renderTrigger: (openPicker: () => void) => React.ReactNode;
}

const CATEGORIES: { key: SymbolCategoryKey; label: "catAll" | "catFavorites" | "catIndices" | "catFx" | "catCrypto" | "catCommodities" }[] = [
  { key: "all", label: "catAll" },
  { key: "favorites", label: "catFavorites" },
  { key: "index", label: "catIndices" },
  { key: "commodity", label: "catCommodities" },
  { key: "fx", label: "catFx" },
  { key: "crypto", label: "catCrypto" },
];

export function SymbolPickerPopover({ registry, activeSymbol, onSelect, quotes = {}, lang, enableShortcut = true, renderTrigger }: SymbolPickerPopoverProps) {
  const dict = AETHER_I18N[lang];
  const tr = lang === "tr";
  const { favorites, toggleFavorite } = useFavoriteSymbols();
  const [open, setOpen] = useState(false);
  useOverlayFeedback(open);
  const [category, setCategory] = useState<SymbolCategoryKey>("all");
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement | null>(null);
  const panelRef = useRef<HTMLDivElement | null>(null);
  const returnFocus = useRef<HTMLElement | null>(null);

  const show = useCallback(() => {
    returnFocus.current = document.activeElement as HTMLElement | null;
    setOpen(true);
  }, []);
  const hide = useCallback(() => {
    setOpen(false);
    setQuery("");
    returnFocus.current?.focus?.();
  }, []);

  useEffect(() => {
    if (!enableShortcut) return;
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (open) hide();
        else show();
      } else if (e.key === "Escape" && open) {
        hide();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [enableShortcut, open, show, hide]);

  useEffect(() => {
    if (!open) return;
    // Dokunmatikte klavye listenin yarısını örter; yalnız arama kutusuna dokununca açılır
    const touch = window.matchMedia?.("(pointer: coarse)")?.matches;
    (touch ? panelRef.current : inputRef.current)?.focus();
  }, [open]);

  const found = useMemo(() => {
    const q = query.trim().toLocaleLowerCase(lang);
    return registry.filter((item) => {
      if (!matchSymbolCategory(item, category, favorites)) return false;
      return !q || [marketName(item.symbol, true), marketName(item.symbol, false), item.symbol, item.label, item.full_name, ...(item.news_aliases ?? [])].join(" ").toLocaleLowerCase(lang).includes(q);
    });
  }, [registry, category, favorites, query, lang]);

  const pick = (symbol: CanonicalSymbol) => {
    onSelect(symbol);
    hide();
  };

  return (
    <>
      {renderTrigger(show)}
      {open && (
        <div className="fixed inset-0 z-[100] flex items-start justify-center bg-[#020307]/75 p-3 pt-[max(0.75rem,env(safe-area-inset-top))] sm:pt-20" onClick={hide}>
          <div ref={panelRef} tabIndex={-1} role="dialog" aria-modal="true" aria-label={dict.allMarketsBtn} onClick={(e) => e.stopPropagation()} className="flex max-h-[min(80dvh,720px)] w-full max-w-[560px] flex-col overflow-hidden rounded-3xl bg-panel text-ink shadow-elev-3 !outline-none">
            <div className="flex items-center gap-2 p-3">
              <label className="flex h-12 flex-1 items-center gap-3 rounded-full bg-well px-5 focus-within:outline focus-within:outline-[3px] focus-within:outline-brand">
                <Search size={18} className="shrink-0 text-ink-2" aria-hidden />
                <input
                  ref={inputRef}
                  value={query}
                  aria-label={dict.allMarketsBtn}
                  onChange={(e) => setQuery(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && found[0]) {
                      e.preventDefault();
                      pick(found[0].symbol);
                    }
                  }}
                  placeholder={dict.searchInstruments}
                  className="w-full bg-transparent text-base !outline-none placeholder:text-ink-3"
                />
              </label>
              <button type="button" onClick={hide} aria-label={dict.closeSheet} className="flex h-11 w-11 items-center justify-center rounded-full text-ink-2 hover:bg-raised hover:text-ink">
                <X size={20} aria-hidden />
              </button>
            </div>

            <div className="flex shrink-0 gap-2 overflow-x-auto px-4 pb-3 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
              {CATEGORIES.map((c) => (
                <button key={c.key} type="button" aria-pressed={category === c.key} onClick={() => setCategory(c.key)} className={`h-10 shrink-0 rounded-full px-4 text-[15px] ${category === c.key ? "bg-ink font-semibold text-canvas" : "bg-raised"}`}>
                  {dict[c.label]}
                </button>
              ))}
            </div>

            <ul className="min-h-0 overflow-y-auto px-2 pb-3">
              {found.length === 0 && <li className="py-10 text-center text-[15px] text-ink-2">{dict.noInstrumentMatch}</li>}
              {found.map((item) => {
                const fav = favorites.includes(item.symbol);
                const q = quotes[item.symbol];
                const name = marketName(item.symbol, tr, item.full_name);
                return (
                  <li key={item.symbol} className={`flex items-center rounded-2xl ${item.symbol === activeSymbol ? "bg-raised" : "hover:bg-raised"}`}>
                    <button type="button" aria-pressed={fav} aria-label={`${fav ? dict.unpinFavorite : dict.pinFavorite} · ${name}`} title={fav ? dict.unpinFavorite : dict.pinFavorite} onClick={() => toggleFavorite(item.symbol)} className={`flex h-12 w-11 shrink-0 items-center justify-center ${fav ? "text-warn" : "text-ink-3 hover:text-ink"}`}>
                      <Star size={19} fill={fav ? "currentColor" : "none"} aria-hidden />
                    </button>
                    <button type="button" aria-current={item.symbol === activeSymbol || undefined} onClick={() => pick(item.symbol)} className="flex min-h-[56px] min-w-0 flex-1 items-center gap-3 pr-4 text-left">
                      <span className="min-w-0 flex-1 truncate text-base font-medium">{name}</span>
                      {q?.price ? (
                        <span className="shrink-0 text-right">
                          <span className="block text-[15px] font-semibold tabular-nums">{formatPrice(q.price, item.decimals)}</span>
                          {typeof q.change_pct === "number" && <Change value={q.change_pct} className="text-[13px]" />}
                        </span>
                      ) : null}
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        </div>
      )}
    </>
  );
}
