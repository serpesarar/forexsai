"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ChevronDown, Search, Star, X } from "lucide-react";
import { AETHER_I18N, type AetherLang } from "./i18n";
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

export function getAssetAccent(assetClass: string): string {
  switch (assetClass) {
    case "index":
      return "#4F8CFF";
    case "metal":
      return "#F5A623";
    case "energy":
      return "#16C784";
    case "crypto":
      return "#9E86F0";
    case "fx":
    case "jpy_fx":
      return "#38BDF8";
    default:
      return "#9AA4B2";
  }
}

export interface SymbolPickerPopoverProps {
  registry: SymbolRegistryItem[];
  activeSymbol: CanonicalSymbol;
  onSelect: (symbol: CanonicalSymbol) => void;
  quotes?: Record<string, LiveQuoteEntry>;
  lang: AetherLang;
  isLight?: boolean;
  compactTrigger?: boolean;
  enableShortcut?: boolean;
}

export function SymbolPickerPopover({
  registry,
  activeSymbol,
  onSelect,
  quotes = {},
  lang,
  isLight = false,
  compactTrigger = false,
  enableShortcut = true,
}: SymbolPickerPopoverProps) {
  const dict = AETHER_I18N[lang];
  const { favorites, toggleFavorite, isFavorite } = useFavoriteSymbols();

  const [open, setOpen] = useState(false);
  const [category, setCategory] = useState<SymbolCategoryKey>("all");
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!enableShortcut) return;
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((v) => !v);
      } else if (e.key === "Escape" && open) {
        setOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [enableShortcut, open]);

  useEffect(() => {
    if (open) {
      setTimeout(() => inputRef.current?.focus(), 40);
    } else {
      setQuery("");
    }
  }, [open]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return registry.filter((item) => {
      if (!matchSymbolCategory(item, category, favorites)) return false;
      if (!q) return true;
      const haystack = [
        item.symbol,
        item.label,
        item.full_name,
        item.asset_class,
        ...(item.news_aliases ?? []),
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(q);
    });
  }, [registry, category, favorites, query]);

  const categories: { key: SymbolCategoryKey; label: string }[] = [
    { key: "all", label: `${dict.catAll} (${registry.length})` },
    { key: "favorites", label: `★ ${dict.catFavorites}` },
    { key: "index", label: dict.catIndices },
    { key: "fx", label: dict.catFx },
    { key: "crypto", label: dict.catCrypto },
    { key: "commodity", label: dict.catCommodities },
  ];

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        title={`${dict.allMarketsBtn} (${registry.length}) ⌘K`}
        className={`flex shrink-0 items-center gap-1.5 rounded-[8px] border px-2.5 transition cursor-pointer ${
          compactTrigger ? "h-7 text-[11px]" : "h-7.5 text-[11.5px]"
        } font-medium ${
          isLight
            ? "border-black/[0.08] bg-[#F2F2F7] text-[#1D1D1F] hover:bg-[#E6E6EC]"
            : "border-white/[0.08] bg-[#1D1E24] text-[#E6EDF3] hover:border-[#4F8CFF]/45 hover:bg-[#23252E]"
        }`}
      >
        <Search className="h-3.5 w-3.5 text-[#4F8CFF]" />
        <span>{dict.allMarketsBtn}</span>
        <span
          className={`rounded-[5px] px-1 py-0.5 font-mono text-[9.5px] ${
            isLight ? "bg-black/[0.06] text-[#6E6E73]" : "bg-white/[0.06] text-[#9AA4B2]"
          }`}
        >
          {registry.length}
        </span>
        <ChevronDown className="h-3 w-3 opacity-60" />
      </button>

      {open && (
        <div
          className="fixed inset-0 z-[100] flex items-start justify-center bg-black/55 p-3 pt-14 backdrop-blur-sm sm:pt-20"
          onClick={() => setOpen(false)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label={dict.allMarketsBtn}
            onClick={(e) => e.stopPropagation()}
            className={`w-full max-w-[660px] overflow-hidden rounded-2xl border shadow-2xl ${
              isLight
                ? "border-black/[0.1] bg-[#FAFAFC] text-[#1D1D1F]"
                : "border-white/[0.1] bg-[#14161D] text-[#E6EDF3]"
            }`}
          >
            {/* Search Header */}
            <div
              className={`flex items-center gap-2.5 border-b px-4 py-3 ${
                isLight ? "border-black/[0.07]" : "border-white/[0.07]"
              }`}
            >
              <Search className="h-4 w-4 shrink-0 text-[#4F8CFF]" />
              <input
                ref={inputRef}
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={dict.searchInstruments}
                className="w-full bg-transparent text-[13.5px] outline-none placeholder:text-[#6B7280]"
              />
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-lg p-1 text-[#9AA4B2] transition hover:bg-white/[0.07] hover:text-current cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {/* Category Tabs */}
            <div
              className={`flex items-center gap-1.5 overflow-x-auto border-b px-4 py-2 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden ${
                isLight ? "border-black/[0.06] bg-[#F4F4F6]" : "border-white/[0.06] bg-[#111319]"
              }`}
            >
              {categories.map((c) => {
                const active = category === c.key;
                return (
                  <button
                    key={c.key}
                    type="button"
                    onClick={() => setCategory(c.key)}
                    className={`shrink-0 rounded-lg px-2.5 py-1 text-[11px] font-medium transition cursor-pointer ${
                      active
                        ? "border border-[#4F8CFF]/40 bg-[#4F8CFF]/15 text-[#4F8CFF]"
                        : isLight
                        ? "border border-transparent text-[#6E6E73] hover:bg-black/[0.04]"
                        : "border border-transparent text-[#9AA4B2] hover:bg-white/[0.04] hover:text-[#E6EDF3]"
                    }`}
                  >
                    {c.label}
                  </button>
                );
              })}
            </div>

            {/* Instrument List */}
            <div className="max-h-[60vh] overflow-y-auto p-2">
              {filtered.length === 0 ? (
                <div className="py-10 text-center text-xs text-[#6B7280]">{dict.noInstrumentMatch}</div>
              ) : (
                <div className="grid grid-cols-1 gap-1 sm:grid-cols-2">
                  {filtered.map((item) => {
                    const isSelected = item.symbol === activeSymbol;
                    const fav = isFavorite(item.symbol);
                    const q = quotes[item.symbol];
                    const accent = getAssetAccent(item.asset_class);
                    return (
                      <div
                        key={item.symbol}
                        className={`flex items-center justify-between gap-2 rounded-xl border px-3 py-2 transition ${
                          isSelected
                            ? "border-[#4F8CFF]/45 bg-[#4F8CFF]/10"
                            : isLight
                            ? "border-transparent hover:border-black/[0.08] hover:bg-black/[0.03]"
                            : "border-transparent hover:border-white/[0.08] hover:bg-white/[0.04]"
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => {
                            onSelect(item.symbol);
                            setOpen(false);
                          }}
                          className="flex flex-1 items-center gap-2.5 text-left min-w-0 cursor-pointer"
                        >
                          <span
                            className="h-2 w-2 shrink-0 rounded-full"
                            style={{ background: accent }}
                          />
                          <div className="min-w-0 flex-1">
                            <div className="flex items-center gap-1.5">
                              <span className="truncate text-[12.5px] font-semibold">
                                {item.label}
                              </span>
                              <span className="font-mono text-[9.5px] uppercase text-[#6B7280]">
                                {item.asset_class}
                              </span>
                            </div>
                            <div className="truncate text-[10.5px] text-[#9AA4B2]">
                              {item.full_name}
                            </div>
                          </div>
                          {q && typeof q.price === "number" && q.price > 0 && (
                            <div className="text-right shrink-0">
                              <div className="font-mono text-[11.5px] font-semibold tabular-nums">
                                {formatPrice(q.price, item.decimals)}
                              </div>
                              {typeof q.change_pct === "number" && (
                                <div
                                  className={`font-mono text-[10px] font-medium tabular-nums ${
                                    q.change_pct >= 0 ? "text-[#16C784]" : "text-[#EA3943]"
                                  }`}
                                >
                                  {q.change_pct >= 0 ? "▲+" : "▼"}
                                  {Math.abs(q.change_pct).toFixed(2)}%
                                </div>
                              )}
                            </div>
                          )}
                        </button>

                        <button
                          type="button"
                          onClick={() => toggleFavorite(item.symbol)}
                          title={fav ? dict.unpinFavorite : dict.pinFavorite}
                          className={`shrink-0 rounded-md p-1 transition cursor-pointer ${
                            fav
                              ? "text-[#F5A623] hover:bg-[#F5A623]/10"
                              : "text-[#6B7280] hover:bg-white/[0.06] hover:text-[#E6EDF3]"
                          }`}
                        >
                          <Star className="h-3.5 w-3.5" fill={fav ? "currentColor" : "none"} />
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
