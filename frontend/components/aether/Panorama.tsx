"use client";

import React, { useLayoutEffect, useMemo, useRef, useState } from "react";
import { Layers3, X, MoveHorizontal, Columns2, RotateCw } from "lucide-react";
import { AetherCanvas, type AetherCanvasHandle } from "./AetherCanvas";
import type { AetherLang } from "./i18n";
import { useAetherBundle, TIMEFRAMES } from "./useAetherBundle";
import { formatPrice, formatTimestamp, hydrateChartModel, type ComputedChartModel } from "./chartMath";
import type { ChartType, LayerState, NewsMarkerItem, SymbolRegistryItem } from "./types";
import { StylePicker } from "./StudioControls";
import styles from "./studio.module.css";
import ui from "./panorama.module.css";

type Props = {
  model: ComputedChartModel;
  secondary: ComputedChartModel | null;
  registry: SymbolRegistryItem[];
  chartType: ChartType;
  layers: LayerState;
  clean: LayerState;
  theme: "dark" | "light";
  lang: AetherLang;
  onClose: () => void;
  onSelectNews: (item: NewsMarkerItem) => void;
};

export function PanoramaIcon() {
  return (
    <svg
      width="21"
      height="18"
      viewBox="0 0 24 20"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
    >
      <path d="M1.5 3.5Q12 6 22.5 3.5v13Q12 14 1.5 16.5Z" />
      <path d="M5 10h14m-12-2-2 2 2 2m10-4 2 2-2 2" />
    </svg>
  );
}

export function Panorama({
  model: primary,
  secondary,
  registry,
  chartType,
  layers,
  clean,
  theme,
  lang,
  onClose,
  onSelectNews,
}: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const canvas = useRef<AetherCanvasHandle>(null);
  type Ratio = "32:9" | "21:9" | "fill";
  const [ratio, setRatio] = useState<Ratio>(() => {
    try {
      const stored = localStorage.getItem("forexsai_panorama_ratio");
      if (stored === "fill" || stored === "21:9" || stored === "32:9") return stored;
    } catch {}
    return "32:9";
  });
  const [second, setSecond] = useState(false);
  const [tf, setTf] = useState(primary.timeframe);
  const source = second && secondary ? secondary : primary;
  // Reuse the existing subscription (including streamed events) when possible.
  const existing = [source, primary, secondary].find((m) => m?.symbol === source.symbol && m.timeframe === tf);
  const query = useAetherBundle(source.symbol, tf, !existing);
  const model = useMemo(
    () => existing ?? hydrateChartModel(source.symbol, tf, query.data ?? null, registry, { lang }),
    [existing, source.symbol, tf, query.data, registry, lang],
  );
  const loading = !existing && query.isPending;
  // A failed live request must not silently turn a real series into a preview.
  const unavailable =
    !existing &&
    !loading &&
    (!query.data ||
      query.data.symbol !== source.symbol ||
      query.data.timeframe !== tf ||
      (source.isLive && !model.isLive) ||
      (query.data.candles?.length ?? 0) < 20);
  const ready = !loading && !unavailable;
  const [storyId, setStoryId] = useState<string | null>(null);
  const story = ready ? model.matchedNews.find((item) => item.id === storyId) : null;
  const [showLayers, setShowLayers] = useState(false);
  const [type, setType] = useState(chartType);
  const [hovered, setHovered] = useState<string | null>(null);
  const tr = lang === "tr";
  const bars = model.candles;
  const first = bars[0],
    last = bars[bars.length - 1];
  let high = -Infinity,
    low = Infinity;
  for (const c of bars) {
    if (c.high > high) high = c.high;
    if (c.low < low) low = c.low;
  }
  if (!Number.isFinite(high)) high = 0;
  if (!Number.isFinite(low)) low = 0;
  const price = (value: number) => formatPrice(value, model.decimals);
  const closeLabel = tr ? "Panoramadan çık" : "Exit panorama";
  const switchLabel = tr ? "Diğer grafiğe geç" : "Switch chart";
  const layerLabel = tr ? "Seçili katmanlar" : "Selected layers";

  useLayoutEffect(() => {
    const el = dialog.current!;
    const previous = document.body.style.overflow;
    const previousFocus = document.activeElement;
    if (el.showModal) el.showModal();
    else el.setAttribute("open", "");
    document.body.style.overflow = "hidden";
    return () => {
      el.close?.();
      document.body.style.overflow = previous;
      if (previousFocus instanceof HTMLElement) previousFocus.focus({ preventScroll: true });
    };
  }, []);

  return (
    <dialog
      ref={dialog}
      role="dialog"
      aria-label="Panorama"
      aria-modal="true"
      className={ui.panorama}
      data-ratio={ratio}
      data-theme={theme}
      onKeyDown={(e) => {
        if (e.ctrlKey || e.metaKey || e.altKey) {
          e.stopPropagation();
          return;
        }
        if (dialog.current?.querySelector('[aria-expanded="true"]')) {
          if (e.key !== "Escape") {
            e.stopPropagation();
            return;
          }
          // Let the style picker consume Escape before closing the dialog.
          e.preventDefault();
        } else if (e.key === "Escape" && story) {
          e.preventDefault();
          setStoryId(null);
        } else if (e.key !== "Escape") {
          e.stopPropagation();
          if (e.key === "+" || e.key === "=") canvas.current?.zoomBy(0.8);
          else if (e.key === "-") canvas.current?.zoomBy(1.25);
          else if (e.key.toLowerCase() === "r" || e.key === "0") canvas.current?.resetView();
          else if (e.key.toLowerCase() === "p" && !e.repeat) onClose();
        }
      }}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      <header className={ui.top}>
        <div className={ui.title}>
          <PanoramaIcon />
          <span>Panorama</span>
        </div>
        <div className={ui.ratios} role="group" aria-label={tr ? "Grafik oranı" : "Chart aspect ratio"}>
          {(["32:9", "21:9", "fill"] as const).map((r) => (
            <button
              key={r}
              aria-pressed={ratio === r}
              onClick={() => {
                setRatio(r);
                try {
                  localStorage.setItem("forexsai_panorama_ratio", r);
                } catch {}
              }}
            >
              {r === "fill" ? (tr ? "Doldur" : "Fill") : r}
            </button>
          ))}
        </div>
        <button
          className={ui.exit}
          aria-label={closeLabel}
          title={closeLabel + " (Esc / P)"}
          aria-keyshortcuts="Escape P"
          onClick={onClose}
        >
          <X size={17} />
          <span>{closeLabel}</span>
        </button>
      </header>
      <div className={ui.content}>
        <div className={ui.quote}>
          {secondary && (
            <button
              className={styles.tool}
              aria-label={switchLabel}
              title={
                switchLabel +
                " · " +
                (second ? primary : secondary).label +
                " " +
                (second ? primary : secondary).timeframe
              }
              aria-pressed={second}
              onClick={() => {
                setSecond(!second);
                setTf(second ? primary.timeframe : secondary.timeframe);
                setStoryId(null);
                setHovered(null);
              }}
            >
              <Columns2 size={16} />
            </button>
          )}
          <b>{source.label}</b>
          <strong>{ready && last ? price(last.close) : "—"}</strong>
          <div className={ui.intervals} role="group" aria-label={tr ? "Zaman dilimi" : "Timeframe"}>
            {TIMEFRAMES.map((interval) => (
              <button
                key={interval}
                aria-pressed={tf === interval}
                onClick={() => {
                  setTf(interval);
                  setStoryId(null);
                  setHovered(null);
                }}
              >
                {interval}
              </button>
            ))}
          </div>
          <div className={ui.tools}>
            <StylePicker lang={lang} value={type} change={setType} />
            <button
              className={styles.tool}
              aria-label={layerLabel}
              title={layerLabel}
              aria-pressed={showLayers}
              onClick={() => {
                setShowLayers(!showLayers);
                setHovered(null);
                setStoryId(null);
              }}
            >
              <Layers3 size={16} />
              <span>{tr ? "Katmanlar" : "Layers"}</span>
            </button>
            <button
              className={styles.tool}
              disabled={!ready}
              onClick={() => canvas.current?.resetView()}
              aria-label={tr ? "Tüm mumları sığdır" : "Fit all bars"}
              title={(tr ? "Tüm mumları sığdır" : "Fit all bars") + " (R / 0)"}
              aria-keyshortcuts="R 0"
            >
              <MoveHorizontal size={16} />
              <span>{tr ? "Sığdır" : "Fit"}</span>
            </button>
          </div>
        </div>
        <div className={ui.strip}>
          {!ready ? (
            <div role="status" className={ui.wait}>
              {loading
                ? tr
                  ? "Mumlar yükleniyor…"
                  : "Loading bars…"
                : tr
                  ? "Bu zaman diliminde veri alınamadı."
                  : "Data unavailable for this timeframe."}
              {unavailable && (
                <button className={styles.tool} disabled={query.isFetching} onClick={() => query.refetch()}>
                  <RotateCw size={15} />
                  {tr ? "Yeniden dene" : "Retry"}
                </button>
              )}
            </div>
          ) : (
            <AetherCanvas
              key={source.symbol + tf}
              ref={canvas}
              model={model}
              chartType={type}
              theme={theme}
              lang={lang}
              layers={showLayers ? layers : clean}
              panorama
              alertMode={false}
              selectedNewsId={story?.id ?? null}
              hoveredNewsId={hovered}
              onHoverNews={setHovered}
              onSelectNewsCandle={(item) => {
                if (existing === primary) {
                  onClose();
                  onSelectNews(item);
                } else setStoryId(item.id);
              }}
            />
          )}
          {story && (
            <button className={ui.story} onClick={() => setStoryId(null)}>
              {tr ? story.headline_tr || story.headline_en : story.headline_en || story.headline_tr}
              <X size={15} />
            </button>
          )}
        </div>
        {ready && (
          <div className={ui.summary}>
            <b>
              {bars.length} {tr ? "mum yüklü" : "bars loaded"}
            </b>
            <span>
              {first && last
                ? `${formatTimestamp(first.timestamp, model.timeframe)} — ${formatTimestamp(last.timestamp, model.timeframe)} UTC`
                : "—"}
            </span>
            <span>
              {tr ? "En düşük" : "Low"} <b>{price(low)}</b>
            </span>
            <span>
              {tr ? "En yüksek" : "High"} <b>{price(high)}</b>
            </span>
          </div>
        )}
      </div>
    </dialog>
  );
}
