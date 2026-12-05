"use client";

import React, { useMemo } from "react";
import { AETHER_I18N, type AetherLang } from "./i18n";
import { formatTimestamp, resolveSymbolDisplay } from "./chartMath";
import type { CanonicalSymbol, NewsMarkerItem, SymbolRegistryItem } from "./types";

interface NewsIntelSidebarProps {
  symbol: CanonicalSymbol;
  registry: SymbolRegistryItem[];
  thresholdPct: number;
  newsItems: NewsMarkerItem[];
  lang: AetherLang;
  theme: "dark" | "light";
  open: boolean;
  scope: "relevant" | "all";
  subFilter: "all" | "matched" | "permanent" | "confirmed";
  selectedNewsId: string | null;
  onChangeScope: (s: "relevant" | "all") => void;
  onChangeSubFilter: (f: "all" | "matched" | "permanent" | "confirmed") => void;
  onHoverNews: (id: string | null) => void;
  onFocusNews: (item: NewsMarkerItem) => void;
  onSwitchSymbol: (sym: CanonicalSymbol, item: NewsMarkerItem) => void;
  onScrollList: () => void;
}

export function NewsIntelSidebar({
  symbol,
  registry,
  thresholdPct,
  newsItems,
  lang,
  theme,
  open,
  scope,
  subFilter,
  selectedNewsId,
  onChangeScope,
  onChangeSubFilter,
  onHoverNews,
  onFocusNews,
  onSwitchSymbol,
  onScrollList,
}: NewsIntelSidebarProps) {
  const dict = AETHER_I18N[lang];
  const cfg = resolveSymbolDisplay(symbol, registry);
  const isLight = theme === "light";

  const relevantCount = useMemo(
    () => newsItems.filter((n) => n.affects_current).length,
    [newsItems]
  );

  const filtered = useMemo(() => {
    const out = newsItems.filter((n) => {
      if (scope === "relevant" && !n.affects_current) return false;
      if (subFilter === "matched" && (!n.affects_current || n.candle_index === null)) return false;
      if (subFilter === "permanent" && n.status !== "permanent") return false;
      if (subFilter === "confirmed" && n.status !== "confirmed") return false;
      return true;
    });
    return out.sort((a, b) => {
      const am = a.affects_current ? 1 : 0;
      const bm = b.affects_current ? 1 : 0;
      if (bm !== am) return bm - am;
      return (b.timestamp_ms ?? 0) - (a.timestamp_ms ?? 0) || b.score - a.score;
    });
  }, [newsItems, scope, subFilter]);

  if (!open) return null;

  return (
    <aside
      data-testid="aether-news-sidebar"
      className={`w-[340px] shrink-0 flex flex-col min-h-0 overflow-hidden border-l transition-colors ${
        isLight
          ? "bg-[#FAFAFC] border-black/[0.07] text-[#1D1D1F]"
          : "bg-[#17171A] border-white/[0.065] text-[#F5F5F7]"
      }`}
    >
      {/* Header */}
      <div
        className={`p-3.5 space-y-2.5 border-b ${
          isLight ? "border-black/[0.06]" : "border-white/[0.06]"
        }`}
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span
              className={`w-[7px] h-[7px] rounded-full ${
                isLight ? "bg-[#1E8E5A]" : "bg-[#2CA872]"
              }`}
            />
            <h2
              className={`text-[10.5px] font-semibold uppercase tracking-[0.08em] ${
                isLight ? "text-[#6E6E73]" : "text-[#9898A0]"
              }`}
            >
              {dict.newsHeader}
            </h2>
          </div>
          <span
            className={`text-[11px] font-mono tabular-nums px-2 py-0.5 rounded-[5px] border ${
              isLight
                ? "bg-[#EFEFF4] border-black/[0.05] text-[#6E6E73]"
                : "bg-[#101013] border-white/[0.05] text-[#9898A0]"
            }`}
          >
            {filtered.length}
          </span>
        </div>

        {/* Native macOS Matte Segmented Control: This Chart | All News */}
        <div
          className={`grid grid-cols-2 gap-0.5 p-0.5 rounded-[8px] border ${
            isLight
              ? "bg-[#EAEAEF] border-black/[0.05]"
              : "bg-[#101013] border-white/[0.04]"
          }`}
        >
          <button
            onClick={() => onChangeScope("relevant")}
            className={`py-1.5 px-2.5 rounded-[6px] text-[11.5px] font-medium transition-colors cursor-pointer ${
              scope === "relevant"
                ? isLight
                  ? "bg-white text-[#1D1D1F] shadow-[0_1px_2px_rgba(0,0,0,0.06)] font-semibold"
                  : "bg-[#26262B] text-[#F5F5F7] shadow-[0_1px_2px_rgba(0,0,0,0.35)] font-semibold"
                : isLight
                ? "text-[#6E6E73] hover:text-[#1D1D1F]"
                : "text-[#9898A0] hover:text-[#F5F5F7]"
            }`}
          >
            {dict.scopeRelevant}{" "}
            <span className="opacity-65 tabular-nums ml-0.5">({relevantCount})</span>
          </button>
          <button
            onClick={() => onChangeScope("all")}
            className={`py-1.5 px-2.5 rounded-[6px] text-[11.5px] font-medium transition-colors cursor-pointer ${
              scope === "all"
                ? isLight
                  ? "bg-white text-[#1D1D1F] shadow-[0_1px_2px_rgba(0,0,0,0.06)] font-semibold"
                  : "bg-[#26262B] text-[#F5F5F7] shadow-[0_1px_2px_rgba(0,0,0,0.35)] font-semibold"
                : isLight
                ? "text-[#6E6E73] hover:text-[#1D1D1F]"
                : "text-[#9898A0] hover:text-[#F5F5F7]"
            }`}
          >
            {dict.scopeAll}{" "}
            <span className="opacity-65 tabular-nums ml-0.5">({newsItems.length})</span>
          </button>
        </div>

        {/* Sub-filter Matte Capsules */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-0.5">
          {(
            [
              ["all", dict.filterAll],
              ["matched", dict.filterMatched],
              ["permanent", dict.filterPermanent],
              ["confirmed", dict.filterConfirmed],
            ] as const
          ).map(([k, lbl]) => (
            <button
              key={k}
              onClick={() => onChangeSubFilter(k)}
              className={`px-2.5 py-1 rounded-[6px] text-[11px] font-medium whitespace-nowrap cursor-pointer transition-colors border ${
                subFilter === k
                  ? isLight
                    ? "bg-white border-black/[0.10] text-[#1D1D1F] font-semibold shadow-[0_1px_2px_rgba(0,0,0,0.04)]"
                    : "bg-[#26262B] border-white/[0.10] text-[#F5F5F7] font-semibold"
                  : isLight
                  ? "bg-transparent border-transparent text-[#6E6E73] hover:bg-black/[0.04]"
                  : "bg-transparent border-transparent text-[#9898A0] hover:bg-white/[0.04]"
              }`}
            >
              {lbl}
            </button>
          ))}
        </div>
      </div>

      {/* Verification Threshold Row */}
      <div
        className={`px-3.5 py-2 border-b flex items-center justify-between text-[11px] ${
          isLight
            ? "bg-[#F4F4F7] border-black/[0.05] text-[#6E6E73]"
            : "bg-[#141417] border-white/[0.05] text-[#8E8E96]"
        }`}
      >
        <span>{dict.engineLabel}</span>
        <span
          className={`font-mono font-semibold tabular-nums ${
            isLight ? "text-[#1D1D1F]" : "text-[#E5E5EA]"
          }`}
        >
          {cfg.label} ≥ {thresholdPct.toFixed(2)}%
        </span>
      </div>

      {/* Matte Institutional News Stream */}
      <div
        id="aether-news-scroll"
        onScroll={onScrollList}
        className="flex-1 overflow-y-auto p-3 space-y-2"
      >
        {filtered.length === 0 ? (
          <div className="text-center text-[12px] text-[#86868B] py-10 px-4">{dict.noNewsFound}</div>
        ) : (
          filtered.map((n) => {
            const isSelected = selectedNewsId === n.id;
            const headline = lang === "tr" ? n.headline_tr || n.headline_en : n.headline_en || n.headline_tr;
            const reason = lang === "tr" ? n.reasoning_tr : n.reasoning_en;
            const targetOther = n.symbols[0] || registry[0]?.symbol || "NDX.INDX";

            const cardClass = isLight
              ? isSelected
                ? "bg-white border-black/[0.18] shadow-[0_2px_8px_rgba(0,0,0,0.06)]"
                : "bg-white border-black/[0.06] hover:border-black/[0.12]"
              : isSelected
              ? "bg-[#232329] border-white/[0.18]"
              : "bg-[#1C1C20] border-white/[0.055] hover:bg-[#202025] hover:border-white/[0.10]";

            return (
              <article
                key={n.id}
                id={`aether-news-card-${n.id}`}
                onMouseEnter={() => onHoverNews(n.id)}
                onMouseLeave={() => onHoverNews(null)}
                onClick={() => (n.affects_current ? onFocusNews(n) : onSwitchSymbol(targetOther, n))}
                className={`rounded-[10px] p-3 cursor-pointer transition-colors border ${cardClass}`}
              >
                <div className="flex items-center justify-between gap-2 mb-1.5">
                  <div className="flex items-center gap-1.5 min-w-0">
                    {n.status === "permanent" ? (
                      <span className="px-1.5 py-0.5 rounded-[5px] text-[9.5px] font-semibold tracking-wide bg-[#D69A3A]/14 text-[#D69A3A]">
                        {dict.statusPermanent}
                      </span>
                    ) : n.status === "confirmed" ? (
                      <span
                        className={`px-1.5 py-0.5 rounded-[5px] text-[9.5px] font-semibold tracking-wide ${
                          isLight
                            ? "bg-[#1E8E5A]/12 text-[#1E8E5A]"
                            : "bg-[#2CA872]/14 text-[#2CA872]"
                        }`}
                      >
                        {dict.statusConfirmed}
                      </span>
                    ) : n.status === "pending" ? (
                      <span className="px-1.5 py-0.5 rounded-[5px] text-[9.5px] font-semibold tracking-wide bg-[#648FFF]/14 text-[#648FFF]">
                        {dict.statusPending}
                      </span>
                    ) : (
                      <span
                        className={`px-1.5 py-0.5 rounded-[5px] text-[9.5px] font-semibold tracking-wide ${
                          isLight ? "bg-black/[0.05] text-[#6E6E73]" : "bg-white/[0.07] text-[#9898A0]"
                        }`}
                      >
                        {dict.statusInfo}
                      </span>
                    )}
                    <span className="text-[11px] text-[#8E8E96] truncate">{n.source}</span>
                  </div>
                  <span className="text-[10.5px] font-mono tabular-nums text-[#8E8E96] shrink-0">
                    {n.timestamp_ms ? formatTimestamp(n.timestamp_ms) : "LIVE"}
                  </span>
                </div>

                <h3 className="text-[12.5px] font-semibold leading-[1.38] tracking-[-0.01em] mb-1">
                  {headline}
                </h3>
                <p
                  className={`text-[11.5px] leading-[1.46] line-clamp-2 mb-2.5 ${
                    isLight ? "text-[#6E6E73]" : "text-[#9898A0]"
                  }`}
                >
                  {reason}
                </p>

                <div
                  className={`flex items-center justify-between gap-2 pt-2 border-t ${
                    isLight ? "border-black/[0.05]" : "border-white/[0.055]"
                  }`}
                >
                  <div className="flex flex-wrap items-center gap-1">
                    {n.symbols.slice(0, 3).map((s) => {
                      const meta = resolveSymbolDisplay(s, registry);
                      const isCurr = s === symbol;
                      return (
                        <span
                          key={s}
                          className={`px-1.5 py-0.5 rounded-[5px] text-[10px] font-mono tabular-nums ${
                            isCurr
                              ? isLight
                                ? "bg-black/[0.06] text-[#1D1D1F] font-semibold"
                                : "bg-[#26262B] text-[#F5F5F7] font-semibold"
                              : isLight
                              ? "bg-black/[0.035] text-[#6E6E73]"
                              : "bg-white/[0.04] text-[#8E8E96]"
                          }`}
                        >
                          {meta.label}
                          {isCurr && n.move_pct !== 0 && (
                            <b
                              className={
                                n.move_pct >= 0
                                  ? isLight
                                    ? "text-[#1E8E5A] ml-1"
                                    : "text-[#2CA872] ml-1"
                                  : isLight
                                  ? "text-[#C93B47] ml-1"
                                  : "text-[#D94B57] ml-1"
                              }
                            >
                              {n.move_pct >= 0 ? "+" : ""}
                              {n.move_pct.toFixed(2)}%
                            </b>
                          )}
                        </span>
                      );
                    })}
                  </div>

                  {n.affects_current ? (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        onFocusNews(n);
                      }}
                      className={`shrink-0 px-2.5 py-1 rounded-[6px] text-[10.5px] font-semibold transition-colors cursor-pointer border ${
                        isLight
                          ? "bg-[#EFEFF4] border-black/[0.07] text-[#1D1D1F] hover:bg-[#E5E5EC]"
                          : "bg-[#26262B] border-white/[0.08] text-[#E5E5EA] hover:bg-[#2D2D33]"
                      }`}
                    >
                      ◎ {dict.focusCandle}
                    </button>
                  ) : (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        onSwitchSymbol(targetOther, n);
                      }}
                      className={`shrink-0 px-2.5 py-1 rounded-[6px] text-[10.5px] font-medium transition-colors cursor-pointer border ${
                        isLight
                          ? "bg-transparent border-black/[0.06] text-[#6E6E73] hover:text-[#1D1D1F]"
                          : "bg-transparent border-white/[0.06] text-[#9898A0] hover:text-[#F5F5F7]"
                      }`}
                    >
                      ↗ {dict.switchSymbol}
                    </button>
                  )}
                </div>
              </article>
            );
          })
        )}
      </div>

      {/* Subtle Matte Footer Legend */}
      <div
        className={`px-3.5 py-2 border-t flex items-center justify-between text-[10.5px] ${
          isLight
            ? "bg-[#F4F4F7] border-black/[0.06] text-[#6E6E73]"
            : "bg-[#141417] border-white/[0.06] text-[#8E8E96]"
        }`}
      >
        <span className="flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-[#D69A3A]" />
          {dict.legPerm}
        </span>
        <span className="flex items-center gap-1.5">
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              isLight ? "bg-[#1E8E5A]" : "bg-[#2CA872]"
            }`}
          />
          {dict.legConf}
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-[#648FFF]" />
          {dict.legPend}
        </span>
      </div>
    </aside>
  );
}
