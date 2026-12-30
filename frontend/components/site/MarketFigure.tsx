"use client";

import { useI18n } from "@/lib/i18n";
import { useSiteCopy } from "@/lib/site";
import { BAND, CANDLES, LEVELS, VOTES } from "./figureData";

const W = 640, H = 300, STEP = 12, BODY = 7, LEFT = 14;
const MIN = 30, MAX = 82;
const x = (i: number) => LEFT + i * STEP;
const y = (v: number) => Math.round((H - ((v - MIN) / (MAX - MIN)) * H) * 10) / 10;

const LAST = CANDLES.length - 1;
const upper = BAND.map(([s, , hi]) => `${x(LAST + s)},${y(hi)}`);
const lower = BAND.map(([s, lo]) => `${x(LAST + s)},${y(lo)}`).reverse();
const TONE = { buy: "text-up", sell: "text-down", hold: "text-ink-2" } as const;
const BAR = { buy: "bg-up", sell: "bg-down", hold: "bg-ink-4" } as const;

function Chart({ labels }: { labels: { resistance: string; support: string; band: string } }) {
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="block w-full" aria-hidden>
      {[0.2, 0.4, 0.6, 0.8].map((f) => (
        <line key={f} x1={0} x2={W} y1={H * f} y2={H * f} className="stroke-line/[0.06]" />
      ))}
      <line x1={0} x2={W} y1={y(LEVELS.resistance)} y2={y(LEVELS.resistance)} strokeDasharray="4 5" className="stroke-down/60" />
      <line x1={0} x2={W} y1={y(LEVELS.support)} y2={y(LEVELS.support)} strokeDasharray="4 5" className="stroke-up/60" />
      <polygon points={[...upper, ...lower].join(" ")} className="fill-brand/[0.16] stroke-brand/50" />
      {CANDLES.map((k, i) => {
        const up = k.c >= k.o;
        return (
          <g key={i} className={up ? "fill-up stroke-up" : "fill-down stroke-down"}>
            <line x1={x(i)} x2={x(i)} y1={y(k.h)} y2={y(k.l)} />
            <rect x={x(i) - BODY / 2} y={y(Math.max(k.o, k.c))} width={BODY} height={Math.max(1.5, Math.abs(y(k.o) - y(k.c)))} stroke="none" rx={1} />
          </g>
        );
      })}
      <g className="text-[14px] font-medium [&>text]:[paint-order:stroke]" strokeWidth={4} stroke="rgb(var(--fx-panel))">
        <text x={8} y={y(LEVELS.resistance) - 7} className="fill-down">{labels.resistance}</text>
        <text x={W - 6} y={y(LEVELS.support) + 17} textAnchor="end" className="fill-up">{labels.support}</text>
        <text x={W - 6} y={y(BAND.at(-1)![1]) + 18} textAnchor="end" className="fill-brand">{labels.band}</text>
      </g>
    </svg>
  );
}

/** Panelin sinyal ekranının temsili kopyası; veri gerçek değildir ve altında bunu söyler. */
export function MarketFigure({ compact = false }: { compact?: boolean }) {
  const { figure, home } = useSiteCopy();
  const { locale } = useI18n();
  const level = [[figure.entry, LEVELS.entry, "text-ink"], [figure.target, LEVELS.target, "text-up"], [figure.stop, LEVELS.stop, "text-down"]] as const;
  return (
    <figure>
      <div role="img" aria-label={figure.alt} className="overflow-hidden rounded-[32px] bg-panel">
        <div className="flex items-center justify-between px-6 pb-1 pt-5 text-[15px]">
          <span className="font-semibold text-ink">Nasdaq 100</span>
          <span className="rounded-full bg-raised px-3 py-1 font-medium text-ink-2">{figure.timeframe}</span>
        </div>
        <div className="px-1 py-3"><Chart labels={figure} /></div>
        <div className={`grid ${compact ? "" : "sm:grid-cols-[1fr_1.25fr]"}`}>
          {!compact && (
            <dl className="grid content-center gap-2.5 p-6 pt-3 text-[14px]">
              {level.map(([label, value, tone]) => (
                <div key={label} className="flex justify-between">
                  <dt className="text-ink-2">{label}</dt>
                  <dd className={`tabular-nums ${tone}`}>{(value * 10 + 27_000).toLocaleString(locale === "tr" ? "tr-TR" : "en-US")}</dd>
                </div>
              ))}
            </dl>
          )}
          <div className="p-6 pt-3">
            <p className="text-[14px] font-medium text-ink">{figure.summary}</p>
            <ul className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3">
              {VOTES.map((vote, i) => (
                <li key={i} className="min-w-0">
                  <span className={`block h-1.5 rounded-full ${BAR[vote]}`} />
                  <span className="mt-1.5 flex justify-between gap-1 text-[14px]">
                    <span className="truncate text-ink-2">{home.models[i].short}</span>
                    <span className={`font-medium ${TONE[vote]}`}>{figure[vote]}</span>
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
      <figcaption className="mt-3 text-[14px] text-ink-2">{figure.caption}</figcaption>
    </figure>
  );
}
