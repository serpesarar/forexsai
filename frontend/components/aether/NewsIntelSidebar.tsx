"use client";

import React, { useEffect, useId, useMemo, useRef, useState } from "react";
import {
  Activity,
  Bookmark,
  Clock3,
  ListOrdered,
  Landmark,
  Search,
  Sparkles,
  Zap,
  X,
  ChevronUp,
  ArrowUpRight,
  ChevronRight,
  Crosshair,
  Orbit as OrbitIcon,
  PanelRight,
  Radio,
  SlidersHorizontal,
} from "lucide-react";
import { AETHER_I18N, type AetherLang } from "./i18n";
import { formatPrice, formatTimestamp, resolveSymbolDisplay, type ComputedChartModel } from "./chartMath";
import type { LayerKey, LayerState, NewsMarkerItem, SymbolRegistryItem } from "./types";
import ui from "./orbit.module.css";
import { drawOrbit, orbitPoint, linkedIndex, newsWindow } from "./orbit";
import styles from "./studio.module.css";

interface NewsIntelSidebarProps {
  symbol: string;
  registry: SymbolRegistryItem[];
  model: ComputedChartModel;
  lang: AetherLang;
  theme: "dark" | "light";
  layers: LayerState;
  newsColors: boolean;
  toggleColors: () => void;
  scope: "relevant" | "all";
  subFilter: "all" | "matched" | "permanent" | "confirmed";
  selectedNewsId: string | null;
  hoveredNewsId: string | null;
  onChangeScope: (s: "relevant" | "all") => void;
  onChangeSubFilter: (f: "all" | "matched" | "permanent" | "confirmed") => void;
  onHoverNews: (id: string | null) => void;
  onFocusNews: (item: NewsMarkerItem) => void;
  onSwitchSymbol: (sym: string) => void;
  onScrollList: () => void;
  onClose: () => void;
  onClearNews: () => void;
  ask: () => void;
  analysis: string | null;
  busy: boolean;
  onLayer: (key: LayerKey) => void;
}

function PriceRange({ model, lang }: Pick<NewsIntelSidebarProps, "model" | "lang">) {
  const fill = useId().replace(/:/g, "");
  const bars = model.candles.slice(-48);
  if (bars.length < 2) return null;
  let high = -Infinity;
  let low = Infinity;
  for (const b of bars) {
    if (b.high > high) high = b.high;
    if (b.low < low) low = b.low;
  }
  const last = bars[bars.length - 1].close;
  const change = bars[0].open ? (last / bars[0].open - 1) * 100 : 0;
  const path = bars
    .map(
      (b, i) =>
        (i ? "L" : "M") +
        (3 + (274 * i) / (bars.length - 1)) +
        " " +
        (62 - (56 * (b.close - low)) / (high - low || 1)),
    )
    .join(" ");
  const color = change >= 0 ? "var(--up)" : "var(--down)";
  return (
    <div className={styles.range}>
      <div>
        <Activity size={15} />
        {model.label} · {bars.length} {lang === "tr" ? "mum" : "bars"} · {model.timeframe}
        <b style={{ color }}>
          {change >= 0 ? "+" : ""}
          {change.toFixed(2)}%
        </b>
      </div>
      <svg viewBox="0 0 280 66" preserveAspectRatio="none" style={{ color }} aria-hidden>
        <defs>
          <linearGradient id={fill} x2="0" y2="1">
            <stop stopColor="currentColor" stopOpacity=".32" />
            <stop offset="1" stopColor="currentColor" stopOpacity="0" />
          </linearGradient>
        </defs>
        <path d="M0 18H280M0 36H280M0 54H280" stroke="var(--line)" strokeDasharray="2 3" />
        <path d={path + "V66H3Z"} fill={`url(#${fill})`} />
        <path d={path} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
        <circle cx="277" cy={62 - (56 * (last - low)) / (high - low || 1)} r="3" fill="currentColor" />
      </svg>
      <div>
        <span>
          {lang === "tr" ? "Düşük" : "Low"} <b>{formatPrice(low, model.decimals)}</b>
        </span>
        <span>
          {lang === "tr" ? "Yüksek" : "High"} <b>{formatPrice(high, model.decimals)}</b>
        </span>
      </div>
    </div>
  );
}

function Levels({
  model,
  lang,
  layers,
  onLayer,
}: Pick<NewsIntelSidebarProps, "model" | "lang" | "layers" | "onLayer">) {
  const dict = AETHER_I18N[lang];
  const fmt = (p: number) => formatPrice(p, model.decimals);
  const at = model.candles.length - 1;
  const zone = model.timeMachine;
  const profile = model.profile;
  const ch = model.channel;
  const patterns = [model.harmonic, model.classic].filter(Boolean);
  const rows: [LayerKey, [string, string][]][] = [
    [
      "signals_ema",
      at >= 0
        ? [
            ["EMA 20", fmt(model.ema20[at])],
            ["EMA 50", fmt(model.ema50[at])],
            ["VWAP", fmt(model.vwap[at])],
          ]
        : [],
    ],
    [
      "channel",
      ch && ch.upperNow != null && ch.lowerNow != null
        ? [
            [lang === "tr" ? "Üst Ray" : "Upper Rail", fmt(ch.upperNow)],
            [lang === "tr" ? "Orta Eksen" : "Midline", fmt(ch.midNow ?? (ch.upperNow + ch.lowerNow) / 2)],
            [lang === "tr" ? "Alt Ray" : "Lower Rail", fmt(ch.lowerNow)],
            ...(ch.positionPct != null
              ? [[lang === "tr" ? "Konum · R²" : "Position · R²", `${Math.round(ch.positionPct)}% · ${ch.r2.toFixed(2)}`] as [string, string]]
              : []),
          ]
        : [],
    ],
    [
      "smc_ob",
      model.orderBlocks.slice(0, 4).map((ob) => [
        ob.type === "bull" ? (lang === "tr" ? "Talep OB" : "Demand OB") : lang === "tr" ? "Arz OB" : "Supply OB",
        `${fmt(ob.bottom)}–${fmt(ob.top)}`,
      ]),
    ],
    [
      "profile_gex",
      profile
        ? [
            ["VAH", fmt(profile.vah)],
            ["POC", fmt(profile.poc)],
            ["VAL", fmt(profile.val)],
          ]
        : [],
    ],
    [
      "timemachine",
      zone
        ? [
            ["P95", fmt(zone.p95)],
            ["P50", fmt(zone.p50)],
            ["P05", fmt(zone.p05)],
          ]
        : [],
    ],
    [
      "sr_fakeout",
      model.srZones.map((z) => [
        z.type === "support" ? (lang === "tr" ? "Destek" : "Support") : lang === "tr" ? "Direnç" : "Resistance",
        fmt(z.price),
      ]),
    ],
    [
      "hist_sr",
      model.historicalSr.map((z) => [
        `${z.type === "support" ? (lang === "tr" ? "Makro Destek" : "Macro Support") : lang === "tr" ? "Makro Direnç" : "Macro Resistance"}${z.ageBars ? ` · ${z.ageBars}B` : ""}`,
        fmt(z.price),
      ]),
    ],
    ["confluence", model.confluenceZones.map((z) => [z.layer_count + "×", fmt(z.price_center)])],
    [
      "harmonic",
      patterns.map((pattern) => [
        lang === "tr" ? pattern.name_tr || pattern.name : pattern.name,
        pattern.confidence + "%",
      ]),
    ],
    ["fibo", model.fibo?.levels.map((l) => [String(l.ratio), fmt(l.price)]) ?? []],
  ];
  return (
    <div className={styles.levels}>
      {rows.map(
        ([key, values]) =>
          values.length > 0 && (
            <section key={key}>
              <button aria-pressed={layers[key]} onClick={() => onLayer(key)}>
                {dict.layers[key].name} {key === "timemachine" && zone?.horizonLabel}
                <b aria-hidden />
              </button>
              {values.map(([label, val], i) => (
                <div key={i}>
                  {label}
                  <b>{val}</b>
                </div>
              ))}
            </section>
          ),
      )}
    </div>
  );
}

const statusLabel = (item: NewsMarkerItem, tr: boolean) =>
  ({
    permanent: tr ? "Makro" : "Macro",
    confirmed: tr ? "Onaylı" : "Verified",
    pending: tr ? "Bekliyor" : "Pending",
    info: tr ? "Piyasa" : "Market",
  })[item.status];

const headline = (n: NewsMarkerItem, tr: boolean) =>
  tr ? n.headline_tr || n.headline_en : n.headline_en || n.headline_tr;

function toneOf(item: NewsMarkerItem) {
  return item.affects_current && (item.news_tone === "positive" || item.news_tone === "negative")
    ? item.news_tone
    : "neutral";
}
function toneLabel(item: NewsMarkerItem, tr: boolean) {
  const tone = toneOf(item);
  return tone === "positive"
    ? tr
      ? "↑ Pozitif"
      : "↑ Positive"
    : tone === "negative"
      ? tr
        ? "↓ Negatif"
        : "↓ Negative"
      : tr
        ? "– Nötr"
        : "– Neutral";
}

function Orbit({
  newsColors,
  balance,
  items,
  lang,
  model,
  theme,
  active,
  hover,
  choose,
}: {
  newsColors: boolean;
  balance: NewsMarkerItem["news_tone"];
  items: NewsMarkerItem[];
  lang: AetherLang;
  model: ComputedChartModel;
  theme: "dark" | "light";
  active: string | null;
  hover: (id: string | null) => void;
  choose: (n: NewsMarkerItem) => void;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const tr = lang === "tr";
  useEffect(() => {
    const ctx = canvas.current?.getContext("2d");
    if (ctx) {
      ctx.setTransform(3, 0, 0, 3, 0, 0);
      drawOrbit(ctx, theme === "light", newsColors ? balance : undefined);
    }
  }, [theme, newsColors, balance]);
  const nodes = items.slice(0, 8);
  const [previewId, setPreviewId] = useState<string | null>(null);
  const preview = nodes.find((n) => n.id === previewId);
  const inspect = (id: string | null) => {
    setPreviewId(id);
    hover(id);
  };
  const linked = items.filter((n) => linkedIndex(n, model.candles) !== null).length;
  const macro = items.filter((n) => n.status === "permanent").length;
  return (
    <div className={ui.hero}>
      <div className={ui.summary} data-preview={!!preview}>
        <div className={ui.station}>
          <Radio size={14} />
          {tr ? "HABER RADARI" : "NEWS ORBIT"}
        </div>
        <div className={ui.total}>
          <strong key={items.length}>{String(items.length).padStart(2, "0")}</strong>
          <span>{tr ? "haber" : items.length === 1 ? "story" : "stories"}</span>
        </div>
        <span>
          <Crosshair size={13} />
          {linked} {tr ? "eşleşen" : "linked"}
        </span>
        <span>
          <Landmark size={13} />
          {macro} {tr ? "makro" : "macro"}
        </span>
      </div>
      {preview && (
        <div
          className={ui.readout}
          key={preview.id}
          data-kind={preview.status}
          data-tone={newsColors ? toneOf(preview) : undefined}
          aria-hidden="true"
        >
          <b>{statusLabel(preview, tr)}</b>
          <strong>{headline(preview, tr)}</strong>
          <span>
            {preview.timestamp_ms
              ? formatTimestamp(preview.timestamp_ms, model.timeframe) + (model.timeframe === "1d" ? "" : " UTC")
              : preview.source}
          </span>
        </div>
      )}
      <div className={ui.sphere} role="group" aria-label={tr ? "En yeni sekiz haber" : "Latest eight stories"}>
        <canvas ref={canvas} aria-hidden width={588} height={492} />
        <div className={ui.sweep} />
        {nodes.map((n, i) => {
          const { x, y } = orbitPoint(i, nodes.length);
          const name = headline(n, tr);
          return (
            <button
              key={n.id}
              className={ui.node}
              data-kind={n.status}
              data-tone={newsColors ? toneOf(n) : undefined}
              aria-label={newsColors ? name + " · " + toneLabel(n, tr) : name}
              style={{ left: (x / 196) * 100 + "%", top: (y / 164) * 100 + "%" }}
              data-active={active === n.id}
              onMouseEnter={() => inspect(n.id)}
              onMouseLeave={() => inspect(null)}
              onFocus={() => inspect(n.id)}
              onBlur={() => inspect(null)}
              onClick={() => {
                inspect(null);
                choose(n);
              }}
            >
              <i />
            </button>
          );
        })}
      </div>
    </div>
  );
}

function CandleWindow({ model, item, tr }: { model: ComputedChartModel; item: NewsMarkerItem; tr: boolean }) {
  const data = newsWindow(item, model.candles);
  if (!data) return null;
  const { bars, focus } = data;
  const hi = Math.max(...bars.map((b) => b.high));
  const lo = Math.min(...bars.map((b) => b.low));
  const y = (v: number) => 48 - (40 * (v - lo)) / (hi - lo || 1);
  const x = (i: number) => 137 + (i - focus) * 20;
  const candle = bars[focus];
  const change = candle.open ? (candle.close / candle.open - 1) * 100 : 0;
  const title = tr ? "Eşleşen mum" : "Linked candle";
  return (
    <div className={ui.window}>
      <div>
        <span>
          <Crosshair size={12} />
          {title} · {model.timeframe}
        </span>
        <b style={{ color: change >= 0 ? "var(--up)" : "var(--down)" }}>
          {change >= 0 ? "+" : ""}
          {change.toFixed(2)}%
        </b>
      </div>
      <svg
        viewBox="0 0 274 56"
        preserveAspectRatio="none"
        role="img"
        aria-label={title + " · " + formatTimestamp(candle.timestamp, model.timeframe) + (model.timeframe === "1d" ? "" : " UTC")}
      >
        <path
          d="M0 12H274 M0 28H274 M0 44H274"
          stroke="currentColor"
          strokeOpacity=".17"
          strokeDasharray="2 3"
        />
        <rect x="127" width="20" height="56" fill="currentColor" opacity=".14" rx="4" />
        <path d="M137 0V56" stroke="currentColor" strokeDasharray="2 3" opacity=".9" />
        {bars.map((bar, i) => {
          const color = bar.close >= bar.open ? "var(--up)" : "var(--down)";
          return (
            <g key={i} color={color}>
              <title>
                {formatTimestamp(bar.timestamp, model.timeframe)}
                {model.timeframe === "1d" ? "" : " UTC"} · {formatPrice(bar.close, model.decimals)}
              </title>
              <path d={`M${x(i)} ${y(bar.high)}V${y(bar.low)}`} stroke="currentColor" strokeWidth="1.3" />
              <rect
                x={x(i) - 4.3}
                width="8.6"
                rx="1"
                y={Math.min(y(bar.open), y(bar.close))}
                height={Math.max(1.8, Math.abs(y(bar.open) - y(bar.close)))}
                fill="currentColor"
              />
            </g>
          );
        })}
      </svg>
      <div className={ui.legend}>
        <span>{focus ? "−" + focus + " " + (tr ? "mum" : "bars") : "—"}</span>
        <b>
          {model.timeframe === "1d"
            ? formatTimestamp(candle.timestamp, "1d")
            : formatTimestamp(candle.timestamp).slice(-5) + " UTC"}
        </b>
        <span>
          {bars.length - 1 - focus ? "+" + (bars.length - 1 - focus) + " " + (tr ? "mum" : "bars") : "—"}
        </span>
      </div>
    </div>
  );
}

export function NewsIntelSidebar(props: NewsIntelSidebarProps) {
  const {
    registry,
    model,
    lang,
    theme,
    scope,
    subFilter,
    selectedNewsId,
    hoveredNewsId,
    onChangeScope,
    onChangeSubFilter,
    onHoverNews,
    onFocusNews,
    onSwitchSymbol,
    onScrollList,
    onClose,
    onClearNews,
  } = props;
  const [levels, setLevels] = useState(false);
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState(false);
  const [ranked, setRanked] = useState(false);
  const [savedOnly, setSavedOnly] = useState(false);
  const [saved, setSaved] = useState<string[]>([]);
  const dict = AETHER_I18N[lang];
  const tr = lang === "tr";
  const items = model.newsItems;
  const relevant = useMemo(() => items.filter((n) => n.affects_current), [items]);
  const storageKey = "forexsai_orbit_saved_v1";
  useEffect(() => {
    try {
      const data = JSON.parse(localStorage.getItem(storageKey) || "[]");
      if (Array.isArray(data)) setSaved(data.filter((id) => typeof id === "string").slice(0, 120));
    } catch {}
  }, []);
  function star(id: string) {
    const next = saved.includes(id) ? saved.filter((v) => v !== id) : [id, ...saved].slice(0, 120);
    setSaved(next);
    try {
      localStorage.setItem(storageKey, JSON.stringify(next));
    } catch {}
  }
  const filtered = useMemo(() => {
    const term = query.trim().toLocaleLowerCase(lang);
    const dateOrder = (a: NewsMarkerItem, b: NewsMarkerItem) => (b.timestamp_ms ?? 0) - (a.timestamp_ms ?? 0);
    return (scope === "all" ? items : relevant)
      .filter(
        (n) =>
          (!savedOnly || saved.includes(n.id)) &&
          (subFilter === "all" ||
            (subFilter === "matched" ? linkedIndex(n, model.candles) !== null : n.status === subFilter)) &&
          (!term ||
            [n.headline_en, n.headline_tr, n.source, ...n.symbols]
              .join(" ")
              .toLocaleLowerCase(lang)
              .includes(term)),
      )
      .sort(dateOrder);
  }, [items, relevant, scope, subFilter, query, savedOnly, saved, model.candles, lang]);
  const feed = useMemo(
    () => (ranked ? [...filtered].sort((a, b) => b.score - a.score) : filtered),
    [filtered, ranked],
  );
  const lead = feed.find((n) => n.id === selectedNewsId) ?? feed[0];
  const reset = () => {
    setSavedOnly(false);
    setQuery("");
    onChangeScope("all");
    onChangeSubFilter("all");
  };
  useEffect(() => {
    if (!selectedNewsId) return;
    setLevels(false);
    if (!feed.some((n) => n.id === selectedNewsId)) reset();
    // Only a new chart selection can reset filters, never a normal filter edit.
  }, [selectedNewsId]);
  useEffect(() => {
    onScrollList();
  }, [levels, onScrollList, feed, search, lead, props.newsColors]);
  const choose = (n: NewsMarkerItem) => {
    if (!n.affects_current && n.symbols[0]) onSwitchSymbol(n.symbols[0]);
    else onFocusNews(n);
  };
  const { newsColors, toggleColors } = props;
  const counts = useMemo(
    () =>
      filtered.reduce(
        (counts, n) => {
          counts[toneOf(n)]++;
          return counts;
        },
        { positive: 0, negative: 0, neutral: 0 },
      ),
    [filtered],
  );
  const balance =
    counts.positive === counts.negative
      ? "neutral"
      : counts.positive > counts.negative
        ? "positive"
        : "negative";
  const colorLabel = tr ? "Haber tonuna göre renklendir" : "Color by news tone";
  const searchLabel = tr ? "Başlık, kaynak veya sembol ara" : "Search headlines, sources or symbols";
  const starLabel = tr ? "Yıldızlı haberler" : "Starred news";
  const sortLabel = tr ? "Etki skoruna göre sırala" : "Sort by impact score";
  return (
    <aside
      data-testid="aether-news-sidebar"
      className={`${styles.news} ${ui.panel}`}
      data-mode={theme}
      data-balance={newsColors && !levels ? balance : undefined}
    >
      <div className={styles.tabs}>
        <button aria-pressed={!levels} onClick={() => setLevels(false)}>
          <OrbitIcon size={17} />
          {dict.newsBtn}
        </button>
        <button
          aria-pressed={levels}
          onClick={() => {
            setLevels(true);
            onHoverNews(null);
          }}
        >
          <SlidersHorizontal size={15} />
          {tr ? "Seviyeler" : "Levels"}
        </button>
        {!model.isLive && <span className={ui.demo}>DEMO</span>}
        <button className={styles.tool} title={dict.closeSheet} onClick={onClose}>
          <X size={16} />
        </button>
      </div>
      <div
        id="aether-news-scroll"
        className={styles.scroll}
        onScroll={onScrollList}
        key={levels ? "levels" : "news"}
      >
        {levels ? (
          <>
            <PriceRange model={model} lang={lang} />
            <Levels {...props} />
          </>
        ) : (
          <>
            <Orbit
              newsColors={newsColors}
              balance={balance}
              items={filtered}
              lang={lang}
              model={model}
              theme={theme}
              active={hoveredNewsId ?? lead?.id ?? null}
              hover={onHoverNews}
              choose={choose}
            />
            <div className={ui.controls}>
              <button
                className={ui.toneToggle}
                role="switch"
                aria-checked={newsColors}
                aria-label={colorLabel}
                title={
                  tr
                    ? "Görünen haberlerin tonu. Yönü belirsiz haberler nötr kalır."
                    : "Tone of visible stories. Unclear headlines stay neutral."
                }
                onClick={toggleColors}
              >
                <span>{colorLabel}</span>
                {newsColors && (
                  <span className={ui.counts} aria-hidden>
                    <b>↑ {counts.positive}</b>
                    <b>↓ {counts.negative}</b>
                    <b>– {counts.neutral}</b>
                  </span>
                )}
                <i aria-hidden />
              </button>
              <div className={ui.tools}>
                <div className={ui.scope}>
                  <button
                    aria-pressed={scope === "relevant"}
                    onClick={() => {
                      onClearNews();
                      onChangeScope("relevant");
                    }}
                  >
                    {model.label}
                  </button>
                  <button
                    aria-pressed={scope === "all"}
                    onClick={() => {
                      onClearNews();
                      onChangeScope("all");
                    }}
                  >
                    {dict.scopeAll}
                  </button>
                </div>
                <button
                  aria-label={searchLabel}
                  title={searchLabel}
                  aria-pressed={search}
                  onClick={() => {
                    setSearch(!search);
                    setQuery("");
                  }}
                >
                  <Search size={15} />
                </button>
                <button
                  aria-label={starLabel}
                  title={starLabel}
                  aria-pressed={savedOnly}
                  onClick={() => {
                    onClearNews();
                    setSavedOnly(!savedOnly);
                  }}
                >
                  <Bookmark size={15} fill={savedOnly ? "currentColor" : "none"} />
                </button>
                <button
                  aria-label={sortLabel}
                  title={sortLabel}
                  aria-pressed={ranked}
                  onClick={() => {
                    onClearNews();
                    setRanked(!ranked);
                  }}
                >
                  <ListOrdered size={16} />
                </button>
              </div>
              {search && (
                <div className={ui.search}>
                  <Search size={14} />
                  <input
                    autoFocus
                    aria-label={searchLabel}
                    placeholder={searchLabel}
                    value={query}
                    onChange={(e) => {
                      onClearNews();
                      setQuery(e.target.value);
                    }}
                    onKeyDown={(e) => {
                      if (e.key === "Escape") {
                        e.stopPropagation();
                        setQuery("");
                        setSearch(false);
                      }
                    }}
                  />
                  <button
                    onClick={() => {
                      setQuery("");
                      setSearch(false);
                    }}
                    aria-label={dict.closeSheet}
                  >
                    <X size={14} />
                  </button>
                </div>
              )}
              <div className={ui.tags}>
                {(
                  [
                    ["all", dict.filterAll],
                    ["matched", tr ? "Eşleşen" : "Linked"],
                    ["permanent", tr ? "Makro" : "Macro"],
                    ["confirmed", tr ? "Onaylı" : "Verified"],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    aria-pressed={subFilter === key}
                    onClick={() => {
                      onClearNews();
                      onChangeSubFilter(key);
                    }}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
            {ranked && <div className={ui.order}>{sortLabel} ↓</div>}
            {!feed.length && (
              <div className={styles.empty}>
                <Radio size={26} />
                <p>{dict.noNewsFound}</p>
                {items.length ? (
                  <button onClick={reset}>
                    {dict.scopeAll}
                    <ChevronRight size={14} />
                  </button>
                ) : (
                  <button onClick={() => setLevels(true)}>
                    {tr ? "Seviyeleri incele" : "Explore levels"}
                    <ChevronRight size={14} />
                  </button>
                )}
              </div>
            )}
            <div className={ui.timeline}>
              {feed.map((n) => {
                const linked = linkedIndex(n, model.candles) !== null;
                const other = !n.affects_current && n.symbols[0];
                const open = selectedNewsId === n.id;
                const featured = n === lead;
                const reason = tr ? n.reasoning_tr || n.reasoning_en : n.reasoning_en || n.reasoning_tr;
                const Icon =
                  { permanent: Landmark, confirmed: Zap, pending: Clock3, info: Radio }[n.status] ?? Radio;
                const bookmark = saved.includes(n.id);
                const name = headline(n, tr);
                const score = Math.min(100, Math.max(0, Math.round(n.score || 0)));
                const scoreText = (tr ? "Etki skoru" : "Impact score") + " " + score + "/100";
                return (
                  <article
                    key={n.id}
                    data-kind={n.status}
                    data-tone={newsColors ? toneOf(n) : undefined}
                    data-active={featured}
                    data-hover={hoveredNewsId === n.id}
                    className={ui.story}
                    onMouseEnter={() => onHoverNews(n.id)}
                    onMouseLeave={() => onHoverNews(null)}
                    onFocus={() => onHoverNews(n.id)}
                    onBlur={() => onHoverNews(null)}
                  >
                    <span className={ui.icon}>
                      <Icon size={13} />
                    </span>
                    <button
                      className={ui.mark}
                      title={bookmark ? (tr ? "İşareti kaldır" : "Unsave") : tr ? "Kaydet" : "Save"}
                      aria-pressed={bookmark}
                      onClick={() => star(n.id)}
                    >
                      <Bookmark size={14} fill={bookmark ? "currentColor" : "none"} />
                    </button>
                    <button
                      id={`aether-news-card-${n.id}`}
                      className={ui.headline}
                      aria-pressed={open}
                      onClick={() => (open ? onClearNews() : choose(n))}
                    >
                      <span className={ui.byline}>
                        <b>
                          {newsColors && <>{toneLabel(n, tr)} · </>}
                          {statusLabel(n, tr)}
                        </b>
                        <span>{n.source}</span>
                        <time>{n.timestamp_ms ? formatTimestamp(n.timestamp_ms) : "—"}</time>
                      </span>
                      <strong>{name}</strong>
                      <span className={ui.metrics}>
                        <span aria-label={scoreText} title={scoreText} className={ui.score}>
                          {Array.from({ length: 10 }, (_, i) => (
                            <i key={i} data-lit={i < Math.round(score / 10)} />
                          ))}
                          <b>{score}</b>
                        </span>
                        <span>
                          {n.symbols
                            .slice(0, 2)
                            .map((s) => resolveSymbolDisplay(s, props.registry).label)
                            .join(" · ")}
                        </span>
                        {n.affects_current && n.move_pct !== 0 && (
                          <b
                            title={tr ? "Haber kaydındaki hareket" : "Move reported by the feed"}
                            style={{ color: n.move_pct > 0 ? "var(--up)" : "var(--down)" }}
                          >
                            {n.move_pct > 0 ? "+" : ""}
                            {n.move_pct.toFixed(2)}%
                          </b>
                        )}
                        {open ? (
                          <ChevronUp size={14} />
                        ) : other ? (
                          <ArrowUpRight size={14} />
                        ) : (
                          <ChevronRight size={14} />
                        )}
                      </span>
                    </button>
                    {featured && linked && <CandleWindow model={model} item={n} tr={tr} />}
                    {open && (
                      <div className={ui.explanation}>
                        {props.analysis ||
                          reason ||
                          (tr ? "Açıklama bulunmuyor." : "No explanation available.")}
                      </div>
                    )}
                    {featured && (!open || linked) && (
                      <div className={ui.actions}>
                        <button onClick={() => choose(n)}>
                          {other ? (
                            <ArrowUpRight size={14} />
                          ) : linked ? (
                            <Crosshair size={14} />
                          ) : (
                            <ChevronRight size={14} />
                          )}
                          {other
                            ? dict.switchSymbol
                            : linked
                              ? dict.focusCandle
                              : tr
                                ? "Haberi aç"
                                : "Open story"}
                        </button>
                        {open && linked && model.isLive && n.source !== "Demo" && (
                          <button disabled={props.busy} onClick={props.ask}>
                            <Sparkles size={13} />
                            {props.busy ? "…" : tr ? "AI analizi" : "AI analysis"}
                          </button>
                        )}
                        {open && (
                          <button aria-label={dict.closeSheet} onClick={onClearNews}>
                            <X size={14} />
                          </button>
                        )}
                      </div>
                    )}
                  </article>
                );
              })}
            </div>
          </>
        )}
      </div>
      <div className={ui.footer}>
        <span>
          <Clock3 size={12} />
          UTC
        </span>
        <span>
          {dict.engineLabel}
          <b>
            {model.label} ≥ {model.thresholdPct.toFixed(2)}%
          </b>
        </span>
      </div>
    </aside>
  );
}
