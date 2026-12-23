"use client";

import { useOverlayFeedback } from "@/lib/feedback";
import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  Activity,
  AreaChart,
  BarChart3,
  CandlestickChart,
  Check,
  ChevronDown,
  Clock3,
  Eye,
  EyeOff,
  GitBranch,
  Landmark,
  Layers3,
  LineChart,
  ListFilter,
  MoreHorizontal,
  Newspaper,
  Save,
  ScanLine,
  SlidersHorizontal,
  Trash2,
  TrendingUp,
  Triangle,
  Waves,
  X,
} from "lucide-react";
import { AETHER_I18N, type AetherLang } from "./i18n";
import type { ChartType, LayerKey, LayerState, SavedWorkspaceProfile } from "./types";
import { formatPrice, type ComputedChartModel } from "./chartMath";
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
        {icon ?? <MoreHorizontal size={15} />}
        {label && (
          <>
            <span className={styles.styleLabel}>{label}</span>
            <ChevronDown size={11} />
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
    <Popover title={dict.chartStyleLabel} label={dict.chartTypes[value].short} icon={<Icon size={14} />}>
      {CHART_TYPES.map((type, i) => {
        const Glyph = types[type];
        return (
          <button
            key={type}
            title={dict.chartTypes[type].desc}
            aria-pressed={value === type}
            onClick={() => change(type)}
          >
            <Glyph size={14} />
            {dict.chartTypes[type].short}
            {value === type ? <Check size={13} /> : <kbd aria-hidden>{i + 1}</kbd>}
          </button>
        );
      })}
    </Popover>
  );
}

// Trader-first horizontal top ribbon ordering with Importance Tiers (critical -> high -> context)
const layerItems = [
  ["channel", TrendingUp, "#5e9eff", "critical"],
  ["sr_fakeout", ScanLine, "#ff6b7a", "critical"],
  ["hist_sr", Landmark, "#f0b44c", "critical"],
  ["confluence", Activity, "#2ed49a", "critical"],
  ["smc_ob", Layers3, "#f59e42", "high"],
  ["smc_struct", GitBranch, "#f6c945", "high"],
  ["harmonic", Triangle, "#a78bfa", "high"],
  ["fibo", ListFilter, "#818cf8", "high"],
  ["timemachine", Clock3, "#2dd4bf", "context"],
  ["profile_gex", BarChart3, "#9c8dfb", "context"],
  ["news_pins", Newspaper, "#fb7185", "context"],
  ["signals_ema", Waves, "#94a3b8", "context"],
] as const;

const art = {
  smc: ["#f59e42", "M0 29H10V21H20V25H28V14H41V19H52V7H64V12H76V3H92"],
  harmonic: ["#a78bfa", "M0 28L19 8L37 24L54 14L68 30L88 3"],
  macro: ["#2ed49a", "M0 24H14L19 18L24 26L30 9L37 32L45 4L51 23L58 16L64 24H71L79 11L90 17"],
  full: ["#f0b44c", "M0 30L14 20L20 22L34 9L45 19L56 16L62 23L77 8L84 11L92 5"],
};
export type PresetKey = keyof typeof art;

export interface TopLayerRibbonProps {
  lang: AetherLang;
  layers: LayerState;
  model: ComputedChartModel;
  activePreset: string | null;
  applyPreset: (id: PresetKey) => void;
  clear: () => void;
  toggle: (key: LayerKey) => void;
  solo: LayerKey | null;
  setSolo: (key: LayerKey | null) => void;
  channelSpan?: number | null;
  setChannelSpan?: (span: number | null) => void;
  channelExtend?: number;
  setChannelExtend?: (bars: number) => void;
  onFitChannel?: () => void;
  name: string;
  setName: (value: string) => void;
  profiles: SavedWorkspaceProfile[];
  save: () => void;
  remove: (id: string) => void;
  restore: (profile: SavedWorkspaceProfile) => void;
  /** Phone layout: a single "Layers" button that opens a bottom sheet instead of the chip ribbon. */
  compact?: boolean;
}

export function TopLayerRibbon({
  lang,
  layers,
  model,
  activePreset,
  applyPreset,
  clear,
  toggle,
  solo,
  setSolo,
  channelSpan,
  setChannelSpan,
  channelExtend,
  setChannelExtend,
  onFitChannel,
  name,
  setName,
  profiles,
  save,
  remove,
  restore,
  compact = false,
}: TopLayerRibbonProps) {
  const dict = AETHER_I18N[lang];
  const tr = lang === "tr";
  const [modesOpen, setModesOpen] = useState(false);
  useOverlayFeedback(modesOpen);
  const [channelOpen, setChannelOpen] = useState(false);
  const ribbonRef = useRef<HTMLDivElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);

  // Close floating Modes popover on outside click; Escape / Android back closes either Modes or Trend dock
  useEffect(() => {
    if (!modesOpen && !channelOpen) return;
    const onPointer = (e: PointerEvent) => {
      const target = e.target as Node;
      if (modesOpen && !ribbonRef.current?.contains(target) && !panelRef.current?.contains(target)) {
        setModesOpen(false);
      }
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setModesOpen(false);
        setChannelOpen(false);
      }
    };
    const onBack = (e: Event) => {
      e.preventDefault();
      setModesOpen(false);
      setChannelOpen(false);
    };
    document.addEventListener("pointerdown", onPointer);
    window.addEventListener("keydown", onKey);
    window.addEventListener("forexsai:android-back", onBack);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("forexsai:android-back", onBack);
    };
  }, [modesOpen, channelOpen]);

  // Auto-close Trend Channel control popover if Trend Channel is turned off
  useEffect(() => {
    if (!layers.channel && solo !== "channel") {
      setChannelOpen(false);
    }
  }, [layers.channel, solo]);

  const counts: Record<LayerKey, number> = {
    smc_ob: model.orderBlocks.length + model.fvgs.length,
    smc_struct: model.structures.length,
    harmonic: Number(!!model.harmonic || !!model.classic),
    sr_fakeout: model.srZones.length,
    hist_sr: model.historicalSr.length,
    fibo: model.fibo?.levels.length ?? 0,
    channel: Number(!!model.channel),
    timemachine: Number(!!model.timeMachine),
    profile_gex: Number(!!model.profile || !!model.gex),
    confluence: model.confluenceZones.length,
    signals_ema: model.ema20.length,
    news_pins: model.matchedNews.length,
  };

  const activeCount = Object.values(layers).filter(Boolean).length;
  const ch = model.channel;
  const activeSpan = ch ? (ch.span ?? ch.endIdx - ch.startIdx + 1) : 120;
  const maxSpan = Math.max(40, model.candles.length);
  const clampedPos = ch?.positionPct != null ? Math.max(0, Math.min(100, ch.positionPct)) : 50;
  const canConfigureChannel = (layers.channel || solo === "channel") && !!ch && !!setChannelSpan && !!setChannelExtend;

  // The phone sheet must escape the toolbar's stacking context, but stay inside .studio for its CSS variables.
  const sheetRoot = compact ? (ribbonRef.current?.closest<HTMLElement>("[data-aether-interactive]") ?? null) : null;

  const renderPanel = (panel: React.ReactElement) => {
    if (!sheetRoot) return panel;
    return createPortal(
      <>
        <button
          type="button"
          aria-label={dict.closeSheet}
          className={styles.shade}
          onClick={() => setModesOpen(false)}
        />
        {panel}
      </>,
      sheetRoot,
    );
  };

  return (
    <div ref={ribbonRef} className={compact ? styles.ribbonCompact : styles.ribbonContainer}>
      {compact ? (
        <button
          type="button"
          className={styles.layersBtn}
          data-testid="mobile-layers-toggle"
          aria-haspopup="dialog"
          aria-expanded={modesOpen}
          aria-label={`${dict.toggleLayers} (${activeCount}/${layerItems.length})`}
          onClick={() => setModesOpen((v) => !v)}
        >
          <Layers3 size={17} />
          <span className={styles.count}>{activeCount}</span>
        </button>
      ) : (
      <div className={styles.ribbonWrap} role="toolbar" aria-label={dict.toggleLayers}>
        {/* Pinned Modes / Presets & Saved Profiles Trigger */}
        <div className={styles.modesAnchor}>
          <button
            type="button"
            className={styles.modesBtn}
            aria-expanded={modesOpen}
            aria-haspopup="dialog"
            title={`${dict.presetsTitle} & ${dict.savedLayoutsTitle}`}
            onClick={() => {
              setModesOpen((v) => !v);
            }}
          >
            <SlidersHorizontal size={11} />
            <span>{dict.workspacesBtn}</span>
            <span className={styles.count}>
              {activeCount}/{layerItems.length}
            </span>
          </button>
        </div>

        <span className={styles.ribbonDivider} aria-hidden />

        {/* Horizontal Importance-Colored Top Layer Ribbon (Zero Left Sidebar!) */}
        <div className={styles.ribbonScroll}>
          {layerItems.map(([key, Icon, color, tier]) => {
            const { name: fullName, short: shortName, sub } = dict.layers[key];
            const on = layers[key];
            const isolated = solo === key;
            const noData = tr ? "Bu aralıkta veri yok" : "No data in this interval";
            const isChannel = key === "channel";
            return (
              <div
                key={key}
                className={styles.chipGroup}
                style={{ "--tone": color } as React.CSSProperties}
                data-active={on || isolated}
                data-tier={tier}
                data-muted={!!solo && !isolated}
                data-solo={isolated}
              >
                <button
                  type="button"
                  role="switch"
                  aria-checked={on}
                  aria-label={fullName}
                  title={counts[key] ? `${fullName} — ${sub}` : `${fullName} · ${noData}`}
                  className={styles.layerChip}
                  onClick={() => {
                    const turningOn = !on;
                    toggle(key);
                    if (isChannel && turningOn && !!ch && !!setChannelSpan && !!setChannelExtend) {
                      setChannelOpen(true);
                      setModesOpen(false);
                    }
                  }}
                  onContextMenu={(e) => {
                    e.preventDefault();
                    setSolo(isolated ? null : key);
                  }}
                >
                  <span className={styles.chipDot} aria-hidden />
                  <Icon size={11} />
                  <span>{shortName}</span>
                  {on && !counts[key] && (
                    <i className={styles.chipNoData} title={noData} aria-label={noData}>
                      –
                    </i>
                  )}
                </button>
                {isChannel && canConfigureChannel && (
                  <button
                    type="button"
                    className={styles.chipGear}
                    aria-expanded={channelOpen}
                    aria-label={dict.channelSettingsTitle}
                    title={`${dict.channelSettingsTitle} (${activeSpan}B)`}
                    onClick={() => {
                      setChannelOpen((v) => !v);
                      setModesOpen(false);
                    }}
                  >
                    <ChevronDown size={11} />
                  </button>
                )}
              </div>
            );
          })}
        </div>
      </div>
      )}

      {/* IN-FLOW 58px MICRO TREND INSPECTOR DOCK — NEVER COVERS THE CHART! */}
      {channelOpen && canConfigureChannel && ch && (
        <div
          className={styles.trendDock}
          data-testid="trend-channel-controls"
          role="region"
          aria-label={dict.channelSettingsTitle}
        >
          <div className={styles.trendDockRow}>
            <span className={styles.trendDockLabel}>
              <TrendingUp size={11} />
              <span>{activeSpan}B</span>
            </span>
            <input
              type="range"
              className={styles.channelRange}
              aria-label={dict.channelSpanLbl}
              min={Math.min(32, maxSpan)}
              max={maxSpan}
              step={1}
              value={Math.max(Math.min(32, maxSpan), Math.min(maxSpan, channelSpan ?? activeSpan))}
              onChange={(e) => setChannelSpan(Number(e.target.value))}
            />
            <div className={styles.channelPills}>
              <button
                type="button"
                className={styles.channelPill}
                aria-pressed={channelSpan === null || channelSpan === undefined}
                onClick={() => setChannelSpan(null)}
              >
                {dict.channelAuto}
              </button>
              {onFitChannel && (
                <button
                  type="button"
                  className={styles.channelPill}
                  title={dict.channelFitBtn}
                  onClick={onFitChannel}
                >
                  ⇔
                </button>
              )}
              <button
                type="button"
                className={styles.trendCloseBtn}
                aria-label={dict.closeSheet}
                onClick={() => setChannelOpen(false)}
              >
                <X size={12} />
              </button>
            </div>
          </div>

          <div className={styles.trendDockRow}>
            <div className={styles.channelPills}>
              {[4, 16, 32].map((ext) => (
                <button
                  key={ext}
                  type="button"
                  className={styles.channelPill}
                  aria-pressed={(channelExtend ?? 4) === ext}
                  onClick={() => setChannelExtend(ext)}
                >
                  +{ext}B
                </button>
              ))}
            </div>

            {ch.positionPct != null && (
              <div
                className={styles.trendPosWrap}
                title={
                  ch.containment != null
                    ? `${dict.channelContainLbl}: ${Math.round(ch.containment * 100)}%`
                    : undefined
                }
              >
                <span className={styles.trendPosText}>
                  {Math.round(ch.positionPct)}%
                  {ch.containment != null ? ` · ${Math.round(ch.containment * 100)}%` : ""}
                </span>
                <div className={styles.channelPosBar} aria-hidden>
                  <div className={styles.channelPosFill} style={{ width: `${clampedPos}%` }} />
                  <div className={styles.channelPosDot} style={{ left: `${clampedPos}%` }} />
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Floating Modes / Smart Workspaces + Solo Focus + Saved Profiles Popover */}
      {modesOpen && renderPanel(
        <div
          ref={panelRef}
          className={compact ? styles.layerSheet : styles.floatingPanel}
          data-testid="aether-modes-popover"
          role="dialog"
          aria-label={dict.presetsTitle}
        >
          <div className={styles.floatingHead}>
            <h3>
              <Layers3 size={15} />
              {compact ? dict.toggleLayers : dict.presetsTitle}
              {compact && (
                <small>
                  ATR {formatPrice(model.atr, model.decimals)}
                </small>
              )}
            </h3>
            <button
              type="button"
              className={styles.tool}
              style={compact ? undefined : { height: 26, minWidth: 26, padding: 0 }}
              aria-label={dict.closeSheet}
              onClick={() => setModesOpen(false)}
            >
              <X size={14} />
            </button>
          </div>
          <div className={styles.floatingBody}>
            <div className={styles.presets}>
              {(Object.keys(art) as PresetKey[]).map((key) => {
                const [color, path] = art[key];
                return (
                  <button
                    key={key}
                    type="button"
                    aria-pressed={activePreset === key}
                    onClick={() => {
                      applyPreset(key);
                      setModesOpen(false);
                    }}
                    style={{ "--tone": color } as React.CSSProperties}
                  >
                    <div className={styles.presetTop}>
                      <span className={styles.presetTitle}>{dict.presets[key]}</span>
                      <span className={styles.presetBadge} aria-hidden="true">{dict.presetBadges[key]}</span>
                    </div>
                    <svg aria-hidden viewBox="0 0 90 36" preserveAspectRatio="none">
                      <path d={path + "V36H0Z"} fill="currentColor" opacity=".16" />
                      <path d={path} stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" fill="none" />
                    </svg>
                  </button>
                );
              })}
            </div>

            <div className={styles.sectionTitle}>
              {dict.layersTitle}
              <button type="button" onClick={clear}>
                {dict.cleanAll}
              </button>
            </div>

            <div className={styles.tierLegend}>
              <span>
                <i style={{ background: "#ff6b7a", boxShadow: "0 0 6px #ff6b7a" }} />
                {dict.tierCritical}
              </span>
              <span>
                <i style={{ background: "#f59e42" }} />
                {dict.tierHigh}
              </span>
              <span>
                <i style={{ background: "#2dd4bf" }} />
                {dict.tierContext}
              </span>
            </div>

            <div className={styles.soloGrid}>
              {layerItems.map(([key, Icon, color, tier]) => {
                const { name: fullName, short: shortName } = dict.layers[key];
                const on = layers[key];
                const isolated = solo === key;
                const focus = isolated
                  ? tr
                    ? "Tümünü geri getir"
                    : "Restore layers"
                  : tr
                    ? "Tek başına göster"
                    : "Show only";
                return (
                  <div
                    key={key}
                    className={styles.soloRow}
                    data-on={on}
                    data-tier={tier}
                    style={{ "--tone": color } as React.CSSProperties}
                  >
                    <button
                      type="button"
                      onClick={() => toggle(key)}
                      title={fullName}
                      {...(compact ? { role: "switch", "aria-checked": on, "aria-label": fullName } : {})}
                    >
                      <span className={styles.chipDot} style={{ opacity: on ? 1 : 0.35 }} />
                      <Icon size={12} />
                      <span>{shortName}</span>
                    </button>
                    <button
                      type="button"
                      className={styles.soloEye}
                      aria-pressed={isolated}
                      aria-label={focus + " · " + fullName}
                      title={focus}
                      onClick={() => {
                        setSolo(isolated ? null : key);
                        setModesOpen(false);
                      }}
                    >
                      {isolated ? <EyeOff size={12} /> : <Eye size={12} />}
                    </button>
                  </div>
                );
              })}
            </div>

            {compact && canConfigureChannel && (
              <button
                type="button"
                className={styles.sheetAction}
                onClick={() => {
                  setChannelOpen(true);
                  setModesOpen(false);
                }}
              >
                <TrendingUp size={15} />
                {dict.channelSettingsTitle}
              </button>
            )}

            <div className={styles.saved}>
              <div className={styles.sectionTitle}>{dict.savedLayoutsTitle}</div>
              <div className={styles.profileRow}>
                <input
                  maxLength={48}
                  value={name}
                  aria-label={dict.saveLayoutPlaceholder}
                  placeholder={dict.saveLayoutPlaceholder}
                  onChange={(e) => setName(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") save();
                  }}
                />
                <button
                  type="button"
                  className={styles.tool}
                  title={dict.saveBtn}
                  disabled={!name.trim()}
                  onClick={save}
                >
                  <Save size={14} />
                </button>
              </div>
              {profiles.map((p) => (
                <div key={p.id} className={styles.profileRow}>
                  <button
                    type="button"
                    onClick={() => {
                      restore(p);
                      setModesOpen(false);
                    }}
                  >
                    {p.name}
                  </button>
                  <button
                    type="button"
                    className={styles.tool}
                    title={(tr ? "Sil · " : "Delete · ") + p.name}
                    onClick={() => remove(p.id)}
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// Legacy alias kept for clean compatibility
export const LayerDock = TopLayerRibbon;
