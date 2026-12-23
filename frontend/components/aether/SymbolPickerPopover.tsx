"use client";

import { useOverlayFeedback } from "@/lib/feedback";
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
      return "#6EA0FF";
    case "metal":
      return "#F0B44C";
    case "energy":
      return "#2ED49A";
    case "crypto":
      return "#9E86F0";
    case "fx":
    case "jpy_fx":
      return "#38BDF8";
    default:
      return "#B0B8C5";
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
  renderTrigger?: (openPicker: () => void) => React.ReactNode;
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
  renderTrigger,
}: SymbolPickerPopoverProps) {
  const dict = AETHER_I18N[lang];
  const { favorites, toggleFavorite, isFavorite } = useFavoriteSymbols();

  const [open, setOpen] = useState(false);
  useOverlayFeedback(open);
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
      {renderTrigger ? (
        renderTrigger(() => setOpen(true))
      ) : (
        <button
          type="button"
          onClick={() => setOpen(true)}
          title={`${dict.allMarketsBtn} (${registry.length}) ⌘K`}
          className={`flex shrink-0 items-center gap-1.5 rounded-[7px] border px-2.5 transition cursor-pointer ${
            compactTrigger ? "h-7 text-[11px]" : "h-7.5 text-[11.5px]"
          } font-medium ${
            isLight
              ? "border-black/[0.12] bg-black/[0.04] text-[#111113] hover:bg-black/[0.08]"
              : "border-white/[0.1] bg-raised text-ink hover:border-white/[0.2] hover:bg-raised"
          }`}
        >
          <Search className="h-3 w-3 opacity-80" />
          <span>{dict.allMarketsBtn}</span>
          <span
            className={`rounded-[4px] px-1.5 py-0.5 font-mono text-[9.5px] ${
              isLight ? "bg-black/[0.08] text-[#6E6E73]" : "bg-white/[0.08] text-ink-2"
            }`}
          >
            {registry.length}
          </span>
          <ChevronDown className="h-3 w-3 opacity-60" />
        </button>
      )}

      {open && (
        <div
          className="fixed inset-0 z-[100] flex items-start justify-center bg-black/70 px-[max(0.75rem,env(safe-area-inset-left))] pr-[max(0.75rem,env(safe-area-inset-right))] pt-[max(0.75rem,env(safe-area-inset-top))] pb-[max(0.75rem,env(safe-area-inset-bottom))] backdrop-blur-md sm:pt-12"
          onClick={() => setOpen(false)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label={dict.allMarketsBtn}
            onClick={(e) => e.stopPropagation()}
            className={`w-full max-w-[640px] overflow-hidden rounded-[14px] border shadow-2xl ${
              isLight
                ? "border-black/[0.12] bg-[#FFFFFF] text-[#111113]"
                : "border-white/[0.12] bg-panel/[0.96] text-ink backdrop-blur-2xl"
            }`}
          >
            {/* Search Header */}
            <div
              className={`flex items-center gap-2.5 border-b px-3.5 py-2.5 ${
                isLight ? "border-black/[0.08]" : "border-white/[0.08]"
              }`}
            >
              <Search className="h-3.5 w-3.5 shrink-0 text-ink-2" />
              <input
                ref={inputRef}
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && filtered.length > 0) {
                    e.preventDefault();
                    onSelect(filtered[0].symbol);
                    setOpen(false);
                  }
                }}
                placeholder={dict.searchInstruments}
                className="w-full bg-transparent text-[13px] outline-none placeholder:text-ink-3"
              />
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-md p-1 text-ink-2 transition hover:bg-white/[0.08] hover:text-current cursor-pointer"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>

            {/* Category Tabs */}
            <div
              className={`flex items-center gap-1 overflow-x-auto border-b px-3.5 py-1.5 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden ${
                isLight ? "border-black/[0.07] bg-[#F5F5F7]" : "border-white/[0.07] bg-canvas"
              }`}
            >
              {categories.map((c) => {
                const active = category === c.key;
                return (
                  <button
                    key={c.key}
                    type="button"
                    onClick={() => setCategory(c.key)}
                    className={`shrink-0 rounded-[7px] px-2.5 py-1 text-[10.5px] font-medium transition cursor-pointer ${
                      active
                        ? isLight
                          ? "bg-[#14161C] text-white font-semibold"
                          : "border border-[#F0B44C]/45 bg-gradient-to-b from-[#2B303E] to-[#1E222D] text-[#F0B44C] font-semibold shadow-[inset_0_1px_0_rgba(255,255,255,0.18)]"
                        : isLight
                        ? "text-[#606675] hover:bg-black/[0.05]"
                        : "text-ink-2 hover:bg-white/[0.07] hover:text-ink"
                    }`}
                  >
                    {c.label}
                  </button>
                );
              })}
            </div>

            {/* Instrument List */}
            <div className="max-h-[min(60dvh,calc(100dvh-130px))] overflow-y-auto p-2">
              {filtered.length === 0 ? (
                <div className="py-10 text-center text-xs text-ink-3">{dict.noInstrumentMatch}</div>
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
                        className={`flex items-center justify-between gap-2 rounded-[9px] border px-2.5 py-1.5 transition ${
                          isSelected
                            ? isLight
                              ? "border-black/25 bg-black/[0.06]"
                              : "border-white/25 bg-[#2C2C2E]"
                            : isLight
                            ? "border-transparent hover:border-black/[0.08] hover:bg-black/[0.03]"
                            : "border-transparent hover:border-white/[0.08] hover:bg-raised"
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
                              <span className="font-mono text-[9.5px] tracking-wide text-ink-3">
                                {(() => {
                                  const map: Record<string, [string, string]> = {
                                    index: ["ENDEKS", "INDEX"],
                                    metal: ["METAL", "METAL"],
                                    energy: ["ENERJİ", "ENERGY"],
                                    fx: ["FX", "FX"],
                                    jpy_fx: ["JPY FX", "JPY FX"],
                                    crypto: ["KRİPTO", "CRYPTO"],
                                    equity: ["HİSSE", "EQUITY"],
                                    custom: ["ÖZEL", "CUSTOM"],
                                  };
                                  const pair = map[item.asset_class?.toLowerCase()];
                                  return pair ? (lang === "tr" ? pair[0] : pair[1]) : item.asset_class.toUpperCase();
                                })()}
                              </span>
                            </div>
                            <div className="truncate text-[10.5px] text-ink-2">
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
                                    q.change_pct >= 0 ? "text-up" : "text-down"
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
                              ? "text-warn hover:bg-warn/10"
                              : "text-ink-3 hover:bg-white/[0.06] hover:text-ink"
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
