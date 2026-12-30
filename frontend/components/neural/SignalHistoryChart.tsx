"use client";

/** Son saatlerin mumları ve o anlarda sistemin görüşü. Yalnız gerçek mumlar ve kayıtlı sinyaller çizilir. */

import { useMemo } from "react";
import { formatNumber } from "@/lib/market/format";
import { useNeuralLocale } from "./i18n";
import type { MapDir } from "@/lib/market/signalMap";

export type WaveDir = MapDir;
export interface WaveCandle { o: number; h: number; l: number; c: number; label?: string }
export interface WaveSegment { from: number; to: number; dir: WaveDir }
export interface ActiveOverlay { dir: WaveDir; entry: number; tps: number[]; sl: number }

const DIR_RGB: Record<WaveDir, string> = {
  BUY: "127, 220, 166",
  SELL: "255, 145, 132",
  HOLD: "179, 161, 173",
  UNKNOWN: "110, 92, 107",
};

const LABEL_GAP = 25;

/** Birbirine yakın fiyatların etiketlerini aşağı doğru açar; hiçbiri ötekini örtmez. */
function spreadLabels<T extends { p: number }>(lines: T[], toY: (p: number) => number): (T & { y: number })[] {
  let last = -Infinity;
  return lines
    .map((l) => ({ ...l, y: toY(l.p) }))
    .sort((a, b) => a.y - b.y)
    .map((l) => ({ ...l, y: (last = Math.max(l.y, last + LABEL_GAP)) }));
}

export default function SignalHistoryChart({
  candles,
  segments,
  active,
  dateLabels,
}: {
  candles: WaveCandle[];
  segments: WaveSegment[];
  active: ActiveOverlay | null;
  dateLabels?: string[]; // one label per segment start, same order as segments
}) {
  const { L } = useNeuralLocale();

  const W = 920;
  const H = 340;
  const PAD_T = 16;
  const PAD_B = 34;
  const PAD_R = 118; // room for TP/SL labels
  const PAD_L = 8;

  const { toY, toX, cw, lo, hi } = useMemo(() => {
    let lo = Infinity;
    let hi = -Infinity;
    for (const c of candles) {
      lo = Math.min(lo, c.l);
      hi = Math.max(hi, c.h);
    }
    if (active) {
      for (const t of [...active.tps, active.sl]) {
        hi = Math.max(hi, t);
        lo = Math.min(lo, t);
      }
    }
    const pad = (hi - lo) * 0.06 || 1;
    lo -= pad;
    hi += pad;
    const innerW = W - PAD_L - PAD_R;
    const cw = innerW / candles.length;
    const toY = (p: number) => PAD_T + (1 - (p - lo) / (hi - lo)) * (H - PAD_T - PAD_B);
    const toX = (i: number) => PAD_L + i * cw + cw / 2;
    return { toY, toX, cw, lo, hi };
  }, [candles, active]);

  // wave path per segment (smooth through closes)
  const segPath = (s: WaveSegment) => {
    const pts: string[] = [];
    for (let i = Math.max(0, s.from); i <= Math.min(candles.length - 1, s.to); i++) {
      pts.push(`${i === s.from ? "M" : "L"} ${toX(i).toFixed(1)} ${toY(candles[i].c).toFixed(1)}`);
    }
    return pts.join(" ");
  };
  const segAreaPath = (s: WaveSegment) => {
    const from = Math.max(0, s.from);
    const to = Math.min(candles.length - 1, s.to);
    let d = `M ${toX(from).toFixed(1)} ${(H - PAD_B).toFixed(1)} `;
    for (let i = from; i <= to; i++) d += `L ${toX(i).toFixed(1)} ${toY(candles[i].c).toFixed(1)} `;
    d += `L ${toX(to).toFixed(1)} ${(H - PAD_B).toFixed(1)} Z`;
    return d;
  };

  const fmt = (p: number) =>
    p >= 1000 ? formatNumber(p, 0) : formatNumber(p, 2);

  const dirWord = (d: WaveDir) =>
    d === "HOLD" ? L("Görüş yok", "No view") : d === "UNKNOWN" ? L("Geçmiş yüklenmedi", "History not loaded") : d === "BUY" ? L("Yukarı", "Up") : L("Aşağı", "Down");
  const shownDirs: WaveDir[] = segments.some((s) => s.dir === "UNKNOWN") ? ["BUY", "SELL", "HOLD", "UNKNOWN"] : ["BUY", "SELL", "HOLD"];
  const lastClose = candles[candles.length - 1].c;
  const lastSeg = segments[segments.length - 1];

  return (
    <div>
      <ul className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink-2">
        {shownDirs.map((d) => (
          <li key={d} className="flex items-center gap-2">
            <span className="h-1.5 w-5 rounded-full" style={{ background: `rgb(${DIR_RGB[d]})` }} />
            {dirWord(d)}
          </li>
        ))}
      </ul>

      <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={L("Son 64 saatin grafiği", "Chart of the last 64 hours")}>
        <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full min-w-[680px]" role="img" aria-label={L("Sinyal geçmişi grafiği", "Signal history chart")}>
          <defs>
            {(Object.keys(DIR_RGB) as WaveDir[]).map((d) => (
              <linearGradient key={d} id={`wave-${d}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={`rgba(${DIR_RGB[d]}, 0.30)`} />
                <stop offset="100%" stopColor={`rgba(${DIR_RGB[d]}, 0)`} />
              </linearGradient>
            ))}
          </defs>

          {/* horizontal gridlines */}
          {[0.25, 0.5, 0.75].map((f) => {
            const y = PAD_T + f * (H - PAD_T - PAD_B);
            const price = hi - f * (hi - lo);
            return (
              <g key={f}>
                <line x1={PAD_L} x2={W - PAD_R} y1={y} y2={y} stroke="rgba(255,226,238,0.08)" strokeWidth="1" />
                <text x={W - PAD_R + 6} y={y + 3} fill="#D6C6CF" fontSize="13">
                  {fmt(price)}
                </text>
              </g>
            );
          })}

          {/* segment tint bands + boundary markers */}
          {segments.map((s, si) => {
            const x0 = toX(Math.max(0, s.from)) - cw / 2;
            const x1 = toX(Math.min(candles.length - 1, s.to)) + cw / 2;
            return (
              <g key={`band-${si}`}>
                <rect x={x0} y={PAD_T} width={x1 - x0} height={H - PAD_T - PAD_B} fill={`rgba(${DIR_RGB[s.dir]}, 0.035)`}>
                  <title>
                    {`${dirWord(s.dir)} · ${dateLabels?.[si] ?? ""}`}
                  </title>
                </rect>
                {si > 0 && <line x1={x0} x2={x0} y1={PAD_T} y2={H - PAD_B} stroke="rgba(255,226,238,0.12)" strokeDasharray="2 4" strokeWidth="1" />}
                {/* direction arrow at segment start */}
                {(s.dir === "BUY" || s.dir === "SELL") && (
                  <text
                    x={toX(s.from)}
                    y={s.dir === "BUY" ? toY(candles[Math.max(0, s.from)].l) + 14 : toY(candles[Math.max(0, s.from)].h) - 8}
                    textAnchor="middle"
                    fontSize="13"
                    fill={`rgb(${DIR_RGB[s.dir]})`}
                  >
                    {s.dir === "BUY" ? "▲" : "▼"}
                  </text>
                )}
                {/* date label */}
                {dateLabels?.[si] && (
                  <text x={x0 + 3} y={H - PAD_B + 14} fill="#D6C6CF" fontSize="13">
                    {dateLabels[si]}
                  </text>
                )}
              </g>
            );
          })}

          {/* candles */}
          {candles.map((c, i) => {
            const x = toX(i);
            const up = c.c >= c.o;
            const col = up ? "#7FDCA6" : "#FF9184";
            return (
              <g
                key={i}
              >
                <line x1={x} x2={x} y1={toY(c.h)} y2={toY(c.l)} stroke={col} strokeOpacity="0.55" strokeWidth="1" />
                <rect
                  x={x - cw * 0.28}
                  y={toY(Math.max(c.o, c.c))}
                  width={cw * 0.56}
                  height={Math.max(1.2, Math.abs(toY(c.o) - toY(c.c)))}
                  fill={col}
                  fillOpacity="0.75"
                  rx="0.5"
                />
              </g>
            );
          })}

          {/* signal wave: area + glowing line per segment */}
          {segments.map((s, si) => (
            <g key={`wave-${si}`}>
              <path
                d={segAreaPath(s)}
                fill={`url(#wave-${s.dir})`}
              />
              <path
                d={segPath(s)}
                fill="none"
                stroke={`rgba(${DIR_RGB[s.dir]}, 0.95)`}
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </g>
          ))}

          {/* active signal overlay: entry / TPs / SL */}
          {active && (
            <g>
              {spreadLabels([
                { p: active.entry, col: "255, 246, 239", tag: L("Giriş", "Entry") },
                ...active.tps.map((t, i) => ({ p: t, col: DIR_RGB.BUY, tag: `${L("Hedef", "Target")} ${i + 1}` })),
                { p: active.sl, col: DIR_RGB.SELL, tag: "Stop" },
              ], toY).map((ln) => (
                <g key={ln.tag}>
                  <line
                    x1={toX(Math.max(0, lastSeg.from))}
                    x2={W - PAD_R}
                    y1={toY(ln.p)}
                    y2={toY(ln.p)}
                    stroke={`rgba(${ln.col}, 0.55)`}
                    strokeWidth="1"
                    strokeDasharray="5 4"
                  />
                  <rect x={W - PAD_R + 2} y={ln.y - 11} width={PAD_R - 6} height={22} rx="11" fill="rgb(35,25,37)" stroke={`rgba(${ln.col}, 0.4)`} strokeWidth="0.6" />
                  <text x={W - PAD_R + 11} y={ln.y + 4.5} fill={`rgb(${ln.col})`} fontSize="13">
                    {ln.tag} {fmt(ln.p)}
                  </text>
                </g>
              ))}
            </g>
          )}

          {/* live price dot */}
          <circle
            cx={toX(candles.length - 1)}
            cy={toY(lastClose)}
            r="4"
            fill={`rgb(${DIR_RGB[lastSeg.dir]})`}
          />
        </svg>
      </div>

      <p className="mt-3 text-[15px] leading-relaxed text-ink-2">
        {L(
          "Son 64 saat. Çizginin rengi, o saat içinde yazılan görüşlerin çoğunluğunu gösterir. Kesikli çizgiler açık sinyalin giriş, hedef ve stop fiyatlarıdır.",
          "The last 64 hours. The line's color shows which view most signals took in that hour. Dashed lines are the open signal's entry, target and stop prices."
        )}
      </p>
    </div>
  );
}
