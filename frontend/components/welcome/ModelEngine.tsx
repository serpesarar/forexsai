"use client";

import { useEffect, useState } from "react";
import { useSiteCopy } from "@/lib/site";
import css from "./landing.module.css";

type Vote = "up" | "down" | "hold";

/** Örnek oylamalar. Üçüncüsünde anlaşamazlar, cevap da kararsız çıkar. */
const ROUNDS: Vote[][] = [
  ["up", "up", "up", "hold", "up", "down"],
  ["down", "down", "hold", "down", "up", "down"],
  ["up", "down", "hold", "up", "down", "hold"],
];
const BEATS = 18;
const BEAT_MS = 340;
const COLOR: Record<Vote | "none", string> = { up: "rgb(var(--fx-up))", down: "rgb(var(--fx-down))", hold: "rgb(var(--fx-ink-3))", none: "rgb(var(--fx-overlay))" };
const ARROW: Record<Vote, string> = { up: "▲", down: "▼", hold: "◆" };

interface Layout {
  id: string;
  w: number;
  h: number;
  node: { w: number; h: number; at: (i: number) => [number, number] };
  core: [number, number, number];
  out: [number, number, number, number];
  wire: (i: number) => string;
  exit: string;
}

const WIDE: Layout = {
  id: "w", w: 1000, h: 500,
  node: { w: 270, h: 66, at: (i) => [0, 17 + i * 80] },
  core: [590, 250, 92],
  out: [800, 195, 200, 110],
  wire: (i) => `M270 ${50 + i * 80} C 400 ${50 + i * 80}, 390 250, 498 250`,
  exit: "M682 250 H800",
};
const TALL: Layout = {
  id: "t", w: 340, h: 600,
  node: { w: 160, h: 58, at: (i) => [i % 2 ? 180 : 0, Math.floor(i / 2) * 72] },
  core: [170, 356, 78],
  out: [60, 500, 220, 96],
  wire: (i) => `M${i % 2 ? 180 : 160} ${29 + Math.floor(i / 2) * 72} Q 170 ${29 + Math.floor(i / 2) * 72}, 170 ${50 + Math.floor(i / 2) * 72} V 278`,
  exit: "M170 434 V500",
};

const corner = ([cx, cy]: number[], r: number, k: number) => {
  const a = (k / 6) * Math.PI * 2 - Math.PI / 2;
  return `${(cx + Math.cos(a) * r).toFixed(1)} ${(cy + Math.sin(a) * r).toFixed(1)}`;
};
const hexagon = (c: number[], r: number) => `M${[0, 1, 2, 3, 4, 5].map((k) => corner(c, r, k)).join("L")}Z`;

export function ModelEngine({ still }: { still: boolean }) {
  const { home, landing, figure } = useSiteCopy();
  const [beat, setBeat] = useState(0);
  const [selected, setSelected] = useState<number | null>(null);

  useEffect(() => {
    if (still) {
      setBeat(BEATS - 1);
      return;
    }
    const timer = setInterval(() => !document.hidden && setBeat((b) => (b + 1) % (BEATS * ROUNDS.length)), BEAT_MS);
    return () => clearInterval(timer);
  }, [still]);

  const round = ROUNDS[Math.floor(beat / BEATS)];
  const seen = (beat % BEATS) - 1;
  const votes = round.map((v, i) => (i < seen ? v : null));
  const count = (v: Vote) => round.filter((x) => x === v).length;
  const result: Vote = count("up") >= 4 ? "up" : count("down") >= 4 ? "down" : "hold";
  const done = seen > 7;
  const word: Record<Vote, string> = { up: figure.buy, down: figure.sell, hold: figure.hold };
  const agree = Math.max(count("up"), count("down"));

  const scene = (l: Layout, className: string) => {
    const pct = (x: number, y: number, w: number, h: number) => ({ left: `${(x / l.w) * 100}%`, top: `${(y / l.h) * 100}%`, width: `${(w / l.w) * 100}%`, height: `${(h / l.h) * 100}%` });
    const [cx, cy, r] = l.core;
    return (
      <div className={`relative w-full ${className}`} style={{ aspectRatio: `${l.w} / ${l.h}` }}>
        <svg viewBox={`0 0 ${l.w} ${l.h}`} className="absolute inset-0 h-full w-full overflow-visible" aria-hidden>
          <defs>
            <radialGradient id={`${l.id}-glow`}>
              <stop offset="0%" stopColor={done ? COLOR[result] : "rgb(var(--fx-warn))"} stopOpacity={0.45} />
              <stop offset="100%" stopColor="rgb(var(--fx-warn))" stopOpacity={0} />
            </radialGradient>
          </defs>
          <circle cx={cx} cy={cy} r={r * 1.9} fill={`url(#${l.id}-glow)`} />
          <path d={hexagon(l.core, r * 1.28)} className={`fill-none stroke-warn/30 ${css.orbit}`} strokeDasharray="2 9" strokeWidth={2} />
          <path d={hexagon(l.core, r * 1.46)} className={`fill-none stroke-info/25 ${css.orbitBack}`} />
          {round.map((_, i) => {
            const v = votes[i];
            const id = `${l.id}-wire-${i}`;
            return (
              <g key={i}>
                <path id={id} d={l.wire(i)} fill="none" stroke={COLOR[v ?? "none"]} strokeOpacity={selected === i ? 1 : 0.55} strokeWidth={selected === i ? 3 : 1.6} className="transition-[stroke] duration-500" />
                {!still && [0, 1.1].map((begin) => (
                  <circle key={begin} r={begin ? 2 : 3.6} fill={v ? COLOR[v] : "rgb(var(--fx-warn))"}>
                    <animateMotion dur={`${2.2 + i * 0.3}s`} begin={`${begin}s`} repeatCount="indefinite"><mpath href={`#${id}`} /></animateMotion>
                  </circle>
                ))}
                {/* Altıgenin bu modele ait dilimi */}
                <path d={`M${cx} ${cy}L${corner(l.core, r, i)}L${corner(l.core, r, i + 1)}Z`} fill={COLOR[v ?? "none"]} fillOpacity={v ? 0.75 : 0.4} strokeWidth={3} className="stroke-canvas transition-[fill,fill-opacity] duration-500" />
              </g>
            );
          })}
          <path d={hexagon(l.core, r * 0.66)} className="fill-canvas" />
          <path d={l.exit} strokeWidth={2.5} strokeDasharray="5 6" fill="none" stroke={done ? COLOR[result] : COLOR.none} className="transition-[stroke] duration-500" />
        </svg>

        {home.models.map(({ name, short }, i) => {
          const v = votes[i];
          return (
            <button
              key={name}
              type="button"
              aria-pressed={selected === i}
              aria-label={name}
              onClick={() => setSelected(selected === i ? null : i)}
              style={pct(...l.node.at(i), l.node.w, l.node.h)}
              className={`absolute flex min-h-11 items-center gap-2.5 rounded-xl border px-3 text-left transition-colors md:px-4 ${selected === i ? "border-warn bg-raised" : "border-line/20 bg-panel hover:border-warn/60"}`}
            >
              <span className="w-4 shrink-0 text-center text-[14px] transition-colors duration-500" style={{ color: COLOR[v ?? "none"] }} aria-hidden>{v ? ARROW[v] : "●"}</span>
              <span className="text-[15px] font-semibold leading-tight text-ink md:text-[16px]">{l.id === "w" ? name : short}</span>
            </button>
          );
        })}

        <div style={pct(cx - r * 0.6, cy - r * 0.5, r * 1.2, r)} className="absolute flex flex-col items-center justify-center text-center">
          <span className="font-display text-[26px] font-bold leading-none tabular-nums text-ink md:text-[32px]">{done ? `${agree}/6` : `${Math.min(6, Math.max(0, seen))}`}</span>
          {done && <span className="mt-1 max-w-[76px] text-[12px] leading-tight text-ink-2">{landing.core}</span>}
        </div>

        <div style={{ ...pct(...l.out), borderColor: done ? COLOR[result] : COLOR.none }} className="absolute flex flex-col items-center justify-center rounded-2xl border bg-panel transition-colors duration-500">
          <span className="text-[14px] text-ink-2">{landing.engineSample}</span>
          <span className="mt-1 font-display text-[24px] font-bold leading-none" style={{ color: done ? COLOR[result] : "rgb(var(--fx-ink-3))" }}>
            {done ? <>{ARROW[result]} {word[result]}</> : "···"}
          </span>
        </div>
      </div>
    );
  };

  return (
    <div>
      {scene(WIDE, "hidden md:block")}
      {scene(TALL, "mx-auto max-w-[400px] md:hidden")}
      <div aria-live="polite" className="mt-8 min-h-[112px] border-t border-line/15 pt-6 sm:min-h-[84px]">
        <p className="font-display text-[20px] font-bold text-ink">{home.models[selected ?? 0].name}</p>
        <p className="mt-1.5 text-[17px] leading-7 text-ink-2">{home.models[selected ?? 0].detail}</p>
      </div>
    </div>
  );
}
