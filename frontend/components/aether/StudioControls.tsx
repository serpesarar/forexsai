"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Activity,
  AreaChart,
  BarChart3,
  CandlestickChart,
  Check,
  ChevronDown,
  Eye,
  EyeOff,
  LineChart,
  MoreHorizontal,
  Save,
  SlidersHorizontal,
  Trash2,
  Waves,
  X,
} from "lucide-react";
import { AETHER_I18N, type AetherLang } from "./i18n";
import type { ChartType, LayerKey, LayerState, SavedWorkspaceProfile } from "./types";
import type { ComputedChartModel } from "./chartMath";
import styles from "./studio.module.css";

const types = {
  candles: CandlestickChart,
  heikin: Activity,
  hollow: BarChart3,
  area: AreaChart,
  line: LineChart,
  bars: SlidersHorizontal,
  baseline: Waves,
};
export const CHART_TYPES = Object.keys(types) as ChartType[];

export function Popover({
  title,
  icon,
  children,
  label,
}: {
  title: string;
  icon?: React.ReactNode;
  children: React.ReactNode;
  label?: string;
}) {
  const [open, setOpen] = useState(false);
  const wrap = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const outside = (e: PointerEvent) => {
      if (!wrap.current?.contains(e.target as Node)) setOpen(false);
    };
    const close = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
        trigger.current?.focus();
      }
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", close);
    };
  }, [open]);
  return (
    <div
      ref={wrap}
      className={styles.popover}
      onBlur={(e) => {
        if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget as Node)) setOpen(false);
      }}
    >
      <button
        ref={trigger}
        className={styles.tool}
        title={title}
        aria-label={title}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        {icon ?? <MoreHorizontal size={20} />}
        {label && (
          <>
            <span className={styles.styleLabel}>{label}</span>
            <ChevronDown size={16} aria-hidden />
          </>
        )}
      </button>
      {open && (
        <div
          className={styles.menu}
          onClick={(e) => {
            if ((e.target as HTMLElement).closest("button")) {
              setOpen(false);
              trigger.current?.focus();
            }
          }}
        >
          {children}
        </div>
      )}
    </div>
  );
}

export function StylePicker({
  lang,
  value,
  change,
}: {
  lang: AetherLang;
  value: ChartType;
  change: (type: ChartType) => void;
}) {
  const dict = AETHER_I18N[lang];
  const Icon = types[value];
  return (
    <Popover title={dict.chartStyleLabel} label={dict.chartTypes[value].short} icon={<Icon size={18} />}>
      {CHART_TYPES.map((type, i) => {
        const Glyph = types[type];
        return (
          <button
            key={type}
            title={dict.chartTypes[type].desc}
            aria-pressed={value === type}
            onClick={() => change(type)}
          >
            <Glyph size={18} />
            {dict.chartTypes[type].short}
            {value === type ? <Check size={16} /> : <kbd aria-hidden>{i + 1}</kbd>}
          </button>
        );
      })}
    </Popover>
  );
}

/** Göstergeler, cevapladıkları soruya göre gruplanır; teknik ad açıklamada kalır. */
const GROUPS: { title: "groupLevels" | "groupTrend" | "groupEvents"; keys: LayerKey[] }[] = [
  { title: "groupLevels", keys: ["sr_fakeout", "hist_sr", "confluence", "smc_ob", "profile_gex"] },
  { title: "groupTrend", keys: ["channel", "signals_ema", "smc_struct", "timemachine"] },
  { title: "groupEvents", keys: ["news_pins", "harmonic", "fibo"] },
];
export const PRESET_KEYS = ["calm", "smc", "harmonic", "macro", "full"] as const;
export type PresetKey = (typeof PRESET_KEYS)[number];

export interface LayersPanelProps {
  lang: AetherLang;
  layers: LayerState;
  model: ComputedChartModel;
  activePreset: string | null;
  applyPreset: (id: PresetKey) => void;
  clear: () => void;
  toggle: (key: LayerKey) => void;
  solo: LayerKey | null;
  setSolo: (key: LayerKey | null) => void;
  channelSpan: number | null;
  setChannelSpan: (span: number | null) => void;
  channelExtend: number;
  setChannelExtend: (bars: number) => void;
  onFitChannel: () => void;
  chartType: ChartType;
  setChartType: (type: ChartType) => void;
  name: string;
  setName: (value: string) => void;
  profiles: SavedWorkspaceProfile[];
  save: () => void;
  remove: (id: string) => void;
  restore: (profile: SavedWorkspaceProfile) => void;
  onClose: () => void;
}

const quiet = "rounded-full px-4 min-h-[40px] text-[15px] transition-colors";
const choice = (on: boolean) => `${quiet} ${on ? "bg-ink font-semibold text-canvas" : "bg-raised font-medium text-ink hover:bg-overlay"}`;

/** Trend kanalının uzunluğu ve ileri uzantısı; yalnız kanal açıkken görünür. */
function ChannelControls({ lang, model, channelSpan, setChannelSpan, channelExtend, setChannelExtend, onFitChannel }: LayersPanelProps) {
  const dict = AETHER_I18N[lang];
  const ch = model.channel;
  if (!ch) return null;
  const span = ch.span ?? ch.endIdx - ch.startIdx + 1;
  const max = Math.max(40, model.candles.length);
  const min = Math.min(32, max);
  const bars = lang === "tr" ? "mum" : "bars";
  return (
    <div className="mb-2 ml-3 space-y-3 rounded-2xl bg-raised p-4" data-testid="trend-channel-controls" role="group" aria-label={dict.channelSettingsTitle}>
      <label className="block text-sm text-ink-2">
        <span className="flex justify-between">
          {dict.channelSpanLbl} <b className="font-semibold text-ink">{span} {bars}</b>
        </span>
        <input
          type="range"
          aria-label={dict.channelSpanLbl}
          min={min}
          max={max}
          value={Math.max(min, Math.min(max, channelSpan ?? span))}
          onChange={(e) => setChannelSpan(Number(e.target.value))}
          className="mt-2 h-6 w-full accent-[rgb(var(--fx-brand))]"
        />
      </label>
      <div className="flex flex-wrap gap-2">
        <button type="button" className={choice(channelSpan === null)} aria-pressed={channelSpan === null} onClick={() => setChannelSpan(null)}>
          {dict.channelAuto}
        </button>
        <button type="button" className={choice(false)} onClick={onFitChannel}>
          {dict.channelFitBtn}
        </button>
      </div>
      <div role="group" aria-label={dict.channelExtendLbl}>
        <p className="mb-2 text-sm text-ink-2">{dict.channelExtendLbl}</p>
        <div className="flex gap-2">
          {[4, 16, 32].map((ext) => (
            <button key={ext} type="button" className={choice(channelExtend === ext)} aria-pressed={channelExtend === ext} onClick={() => setChannelExtend(ext)}>
              {ext} {bars}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

/** Grafiğin yanında açılır, üstünü örtmez: anahtar çevrildiğinde değişiklik hemen görülür. */
export function LayersPanel(props: LayersPanelProps) {
  const { lang, layers, model, activePreset, applyPreset, clear, toggle, solo, setSolo, chartType, setChartType, name, setName, profiles, save, remove, restore, onClose } = props;
  const dict = AETHER_I18N[lang];

  const hasData: Record<LayerKey, boolean> = {
    smc_ob: model.orderBlocks.length + model.fvgs.length > 0,
    smc_struct: model.structures.length > 0,
    harmonic: Boolean(model.harmonic || model.classic),
    sr_fakeout: model.srZones.length > 0,
    hist_sr: model.historicalSr.length > 0,
    fibo: Boolean(model.fibo?.levels.length),
    channel: Boolean(model.channel),
    timemachine: Boolean(model.timeMachine),
    profile_gex: Boolean(model.profile || model.gex),
    confluence: model.confluenceZones.length > 0,
    signals_ema: model.ema20.length > 0,
    news_pins: model.matchedNews.length > 0,
  };

  return (
    <aside className={styles.news} role="region" aria-label={dict.toggleLayers} data-testid="aether-layers-panel">
      <div className="flex items-center justify-between py-3 pl-5 pr-3">
        <h2 className="font-display !text-xl font-bold">{dict.toggleLayers}</h2>
        <button type="button" className={styles.tool} aria-label={dict.closeSheet} onClick={onClose}>
          <X size={20} aria-hidden />
        </button>
      </div>

      <div className={`${styles.scroll} px-3 pb-5`}>
        <section aria-label={dict.presetsTitle} className="px-2 pb-4">
          <h3 className="mb-2 !text-sm font-medium text-ink-2">{dict.presetsTitle}</h3>
          <div className="flex flex-wrap gap-2">
            {PRESET_KEYS.map((key) => (
              <button key={key} type="button" className={choice(activePreset === key)} aria-pressed={activePreset === key} onClick={() => applyPreset(key)}>
                {dict.presets[key]}
              </button>
            ))}
            <button type="button" className={`${quiet} text-ink-2 hover:text-ink`} onClick={clear}>
              {dict.cleanAll}
            </button>
          </div>
        </section>

        {GROUPS.map((group) => (
          <section key={group.title} aria-label={dict[group.title]} className="border-t border-line/10 py-3">
            <h3 className="px-2 pb-1 !text-base font-bold">{dict[group.title]}</h3>
            {group.keys.map((key) => {
              const { name: label, sub } = dict.layers[key];
              const on = layers[key];
              const isolated = solo === key;
              return (
                <React.Fragment key={key}>
                  <div className="flex items-center rounded-2xl hover:bg-raised">
                    <button type="button" role="switch" aria-checked={on} aria-label={label} onClick={() => toggle(key)} className="flex min-h-[56px] min-w-0 flex-1 items-center gap-3 px-2 py-2 text-left">
                      <span aria-hidden className={`relative h-6 w-10 shrink-0 rounded-full transition-colors ${on ? "bg-brand" : "bg-overlay"}`}>
                        <span className={`absolute top-1 h-4 w-4 rounded-full transition-transform ${on ? "translate-x-5 bg-canvas" : "translate-x-1 bg-ink-2"}`} />
                      </span>
                      <span className="min-w-0">
                        <span className="block text-[15px] font-medium">{label}</span>
                        <span className="block text-[13px] leading-snug text-ink-2">{on && !hasData[key] ? dict.noDataHere : sub}</span>
                      </span>
                    </button>
                    <button
                      type="button"
                      aria-pressed={isolated}
                      aria-label={`${isolated ? dict.soloOff : dict.soloOn} · ${label}`}
                      title={isolated ? dict.soloOff : dict.soloOn}
                      onClick={() => setSolo(isolated ? null : key)}
                      className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${isolated ? "text-brand" : "text-ink-3 hover:text-ink"}`}
                    >
                      {isolated ? <EyeOff size={18} aria-hidden /> : <Eye size={18} aria-hidden />}
                    </button>
                  </div>
                  {key === "channel" && (on || isolated) && <ChannelControls {...props} />}
                </React.Fragment>
              );
            })}
          </section>
        ))}

        <section aria-label={dict.chartStyleLabel} className="border-t border-line/10 px-2 py-4">
          <h3 className="mb-2 !text-base font-bold">{dict.chartStyleLabel}</h3>
          <div className="flex flex-wrap gap-2">
            {CHART_TYPES.map((type) => {
              const Glyph = types[type];
              return (
                <button key={type} type="button" aria-pressed={chartType === type} title={dict.chartTypes[type].desc} onClick={() => setChartType(type)} className={`${choice(chartType === type)} flex items-center gap-2`}>
                  <Glyph size={17} aria-hidden />
                  {dict.chartTypes[type].short}
                </button>
              );
            })}
          </div>
        </section>

        <section aria-label={dict.savedLayoutsTitle} className="border-t border-line/10 px-2 pt-4">
          <h3 className="mb-2 !text-base font-bold">{dict.savedLayoutsTitle}</h3>
          <div className="flex gap-2">
            <input
              maxLength={48}
              value={name}
              aria-label={dict.saveLayoutPlaceholder}
              placeholder={dict.saveLayoutPlaceholder}
              onChange={(e) => setName(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") save();
              }}
              className="h-11 min-w-0 flex-1 rounded-full bg-well px-4 text-[15px] placeholder:text-ink-3"
            />
            <button type="button" className={styles.tool} aria-label={dict.saveBtn} title={dict.saveBtn} disabled={!name.trim()} onClick={save}>
              <Save size={18} aria-hidden />
            </button>
          </div>
          {profiles.map((p) => (
            <div key={p.id} className="mt-1 flex items-center rounded-2xl hover:bg-raised">
              <button type="button" className="min-h-[44px] flex-1 px-3 text-left text-[15px]" onClick={() => restore(p)}>
                {p.name}
              </button>
              <button type="button" className="flex h-11 w-11 items-center justify-center text-ink-3 hover:text-ink" aria-label={`${dict.deleteBtn} · ${p.name}`} title={dict.deleteBtn} onClick={() => remove(p.id)}>
                <Trash2 size={17} aria-hidden />
              </button>
            </div>
          ))}
        </section>
      </div>
    </aside>
  );
}
