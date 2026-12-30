"use client";

/**
 * Görüş sayfasının yapı taşları. Her kart aynı sırayı izler:
 * büyük değer, ne anlama geldiğini söyleyen bir cümle, istenirse ayrıntı.
 */

import { useState, type ReactNode } from "react";
import { ArrowDownRight, ArrowUpRight, Minus, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { formatNumber, wholePercent } from "@/lib/market/format";
import { useNeuralLocale, type LFn } from "./i18n";

export type Dir = "BUY" | "SELL" | "HOLD";
type Tone = "pos" | "neg" | "neutral";

export interface ModelVote {
  id: string;
  /** Ne yaptığını söyleyen ad. */
  label: string;
  /** Motorun teknik adı. */
  engine: string;
  dir: Dir;
  conf: number; // 0-100
  note: string;
  /** Model yanıt vermedi: yön uydurulmaz. */
  missing?: boolean;
}

export interface IndicatorItem {
  name: string;
  value: string;
  pct: number; // 0-100
  status: "ok" | "warn" | "bad" | "neutral";
  comment: string;
}

export interface NewsItem {
  time: string;
  title: string;
  sentiment: "pos" | "neg" | "neu";
  impact: 1 | 2 | 3;
  source: string;
  url?: string;
}

export interface SessionInfo {
  name: string;
  open: boolean;
  range: string;
}

export const DIR_TONE: Record<Dir, string> = { BUY: "text-up", SELL: "text-down", HOLD: "text-ink-2" };
export const dirWord = (dir: Dir, L: LFn) => (dir === "BUY" ? L("Yukarı", "Up") : dir === "SELL" ? L("Aşağı", "Down") : L("Kararsız", "Undecided"));
export function DirIcon({ dir, size = 18 }: { dir: Dir; size?: number }) {
  const Icon = dir === "BUY" ? ArrowUpRight : dir === "SELL" ? ArrowDownRight : Minus;
  return <Icon size={size} aria-hidden className={`shrink-0 ${DIR_TONE[dir]}`} />;
}

export function NeuralCard({ title, children, className = "" }: { title: string; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-3xl bg-panel p-5 md:p-6 ${className}`}>
      <h2 className="mb-4 font-display !text-xl font-bold">{title}</h2>
      {children}
    </section>
  );
}

const TONE = { pos: "text-up", neg: "text-down", neutral: "text-ink-2" } as const;

export function Comment({ children, tone = "neutral" }: { children: ReactNode; tone?: Tone }) {
  return <p className={`mt-4 text-[15px] leading-relaxed ${TONE[tone]}`}>{children}</p>;
}

/** Kaynak yok ya da henüz gelmedi. Örnek değer göstermek yerine bu kullanılır. */
export function NoData({ loading, children }: { loading?: boolean; children?: ReactNode }) {
  const { L } = useNeuralLocale();
  if (loading) return <div className="h-24 animate-pulse rounded-2xl bg-raised" role="status" aria-label={L("Yükleniyor", "Loading")} />;
  return <p className="rounded-2xl bg-raised px-5 py-6 text-center text-[15px] text-ink-2">{children ?? L("Bu kaynaktan şu an veri gelmiyor.", "This source isn't sending data right now.")}</p>;
}

function Stat({ label, value, tone = "text-ink" }: { label: string; value: ReactNode; tone?: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-sm text-ink-2">{label}</dt>
      <dd className={`mt-0.5 text-lg font-semibold tabular-nums ${tone}`}>{value}</dd>
    </div>
  );
}

function Meter({ pct, color = "bg-info", label }: { pct: number; color?: string; label?: string }) {
  return (
    <div className="h-2 overflow-hidden rounded-full bg-well" role={label ? "img" : undefined} aria-label={label}>
      <div className={`h-full rounded-full ${color}`} style={{ width: `${Math.min(100, Math.max(0, pct))}%` }} />
    </div>
  );
}

// ── VIX ────────────────────────────────────────────────────────────────────
const VIX_ZONES = [
  { to: 17, tr: "Sakin", en: "Calm", bar: "bg-up", text: "text-up" },
  { to: 24, tr: "Normal", en: "Normal", bar: "bg-info", text: "text-info" },
  { to: 32, tr: "Gergin", en: "Tense", bar: "bg-warn", text: "text-warn" },
  { to: 45, tr: "Panik", en: "Panic", bar: "bg-down", text: "text-down" },
];
const VIX_MIN = 10;
const VIX_MAX = 45;

export function VixGauge({ value, change, comment, tone }: { value: number; change: string; comment: string; tone: Tone }) {
  const { L } = useNeuralLocale();
  const zone = VIX_ZONES.find((z) => value < z.to) ?? VIX_ZONES[VIX_ZONES.length - 1];
  const pct = Math.min(100, Math.max(0, ((value - VIX_MIN) / (VIX_MAX - VIX_MIN)) * 100));
  return (
    <div>
      <p className="flex items-baseline gap-3">
        <span className={`font-display text-4xl font-bold ${zone.text}`}>{L(zone.tr, zone.en)}</span>
        <span className="text-lg font-semibold tabular-nums">{formatNumber(value, 1)}</span>
        <span className="ml-auto text-sm text-ink-2">{change}</span>
      </p>
      <div className="relative mt-5 flex h-2 gap-1" aria-hidden>
        {VIX_ZONES.map((z, i) => (
          <span key={z.tr} className={`rounded-full ${z.bar} ${z === zone ? "" : "opacity-30"}`} style={{ flexGrow: z.to - (i ? VIX_ZONES[i - 1].to : VIX_MIN) }} />
        ))}
        <span className="absolute top-1/2 h-5 w-5 -translate-x-1/2 -translate-y-1/2 rounded-full border-4 border-panel bg-ink" style={{ left: `${pct}%` }} />
      </div>
      <Comment tone={tone}>{comment}</Comment>
    </div>
  );
}

// ── Makro ──────────────────────────────────────────────────────────────────
export function MacroTiles({ items, comment, tone }: { items: { key: string; value: string; z: number | null }[]; comment: string; tone: Tone }) {
  const { L } = useNeuralLocale();
  const NAMES: Record<string, string> = {
    dxy: L("Dolar endeksi", "Dollar index"),
    yield_curve: L("10 ve 2 yıllık faiz farkı", "10-year minus 2-year yield"),
    risk_ratio: L("Risk iştahı", "Risk appetite"),
  };
  const versusUsual = (z: number | null) => (z === null ? "" : Math.abs(z) < 1 ? L("olağan", "as usual") : z > 0 ? L("olağandan yüksek", "above usual") : L("olağandan düşük", "below usual"));
  return (
    <div>
      <dl className="space-y-3">
        {items.map((m) => (
          <div key={m.key} className="flex items-baseline justify-between gap-3">
            <dt className="text-[15px] text-ink-2">{NAMES[m.key] ?? m.key}</dt>
            <dd className="text-right text-lg font-semibold tabular-nums">
              {m.value} <span className="text-sm font-normal text-ink-2">{versusUsual(m.z)}</span>
            </dd>
          </div>
        ))}
      </dl>
      <Comment tone={tone}>{comment}</Comment>
    </div>
  );
}

// ── Göstergeler ────────────────────────────────────────────────────────────
const STATUS = {
  ok: { text: "text-up", bar: "bg-up" },
  warn: { text: "text-warn", bar: "bg-warn" },
  bad: { text: "text-down", bar: "bg-down" },
  neutral: { text: "text-ink", bar: "bg-info" },
};

export function IndicatorList({ items }: { items: IndicatorItem[] }) {
  return (
    <ul className="space-y-5">
      {items.map((it) => (
        <li key={it.name}>
          <p className="flex items-baseline justify-between gap-3">
            <span className="text-[15px] font-medium">{it.comment}</span>
            <span className={`shrink-0 text-[15px] font-semibold tabular-nums ${STATUS[it.status].text}`}>{it.value}</span>
          </p>
          <p className="mb-2 text-sm text-ink-2">{it.name}</p>
          <Meter pct={it.pct} color={STATUS[it.status].bar} />
        </li>
      ))}
    </ul>
  );
}

// ── Haberler ───────────────────────────────────────────────────────────────
export function NewsList({ items }: { items: NewsItem[] }) {
  const { L } = useNeuralLocale();
  const SENT = {
    pos: { label: L("Olumlu", "Good"), cls: "text-up" },
    neg: { label: L("Olumsuz", "Bad"), cls: "text-down" },
    neu: { label: "", cls: "" },
  };
  const relevance = ["", L("az ilgili", "loosely related"), L("ilgili", "related"), L("çok ilgili", "closely related")];
  return (
    <ul className="divide-y divide-line/10">
      {items.map((n) => (
        <li key={`${n.time}-${n.title}`} className="py-3 first:pt-0">
          {n.url ? (
            <a href={n.url} target="_blank" rel="noopener noreferrer" className="text-[15px] font-medium leading-snug hover:underline">{n.title}</a>
          ) : (
            <p className="text-[15px] font-medium leading-snug">{n.title}</p>
          )}
          <p className="mt-1 text-sm text-ink-2">
            {n.sentiment !== "neu" && <span className={SENT[n.sentiment].cls}>{SENT[n.sentiment].label} · </span>}
            {relevance[n.impact]} · {n.source} · {n.time}
          </p>
        </li>
      ))}
    </ul>
  );
}

// ── Borsa saatleri ─────────────────────────────────────────────────────────
export function SessionStrip({ sessions, nextEvent, gateWarning }: { sessions: SessionInfo[]; nextEvent: string; gateWarning?: string }) {
  const { L } = useNeuralLocale();
  const CITY: Record<string, string> = { NY: "New York", LON: L("Londra", "London"), TOK: "Tokyo", SYD: L("Sidney", "Sydney") };
  return (
    <div>
      <ul className="space-y-2.5">
        {sessions.map((s) => (
          <li key={s.name} className="flex items-baseline justify-between gap-3 text-[15px]">
            <span className="font-medium">{CITY[s.name] ?? s.name}</span>
            <span className="tabular-nums text-ink-2">
              {s.range} · <span className={s.open ? "font-semibold text-up" : ""}>{s.open ? L("açık", "open") : L("kapalı", "closed")}</span>
            </span>
          </li>
        ))}
      </ul>
      <Comment>{nextEvent}</Comment>
      {gateWarning && (
        <p className="mt-3 flex items-start gap-2 rounded-2xl bg-raised p-3 text-[15px] text-warn">
          <TriangleAlert size={18} className="mt-0.5 shrink-0" aria-hidden /> {gateWarning}
        </p>
      )}
    </div>
  );
}

// ── Son ortak görüşler ─────────────────────────────────────────────────────
export function DecisionTimeline({ points }: { points: { t: string; dir: Dir; conf: number }[] }) {
  const { L } = useNeuralLocale();
  return (
    <div>
      <ol className="grid gap-2 sm:grid-cols-3 xl:grid-cols-6">
        {points.map((p, i) => (
          <li key={`${p.t}-${i}`} className={`flex items-center justify-between rounded-2xl px-4 py-3 sm:block ${i === points.length - 1 ? "bg-overlay" : "bg-raised"}`}>
            <span className="text-sm tabular-nums text-ink-2">{p.t}</span>
            <span className={`flex items-center gap-1 text-[15px] font-semibold sm:mt-1 ${DIR_TONE[p.dir]}`}>
              <DirIcon dir={p.dir} /> {dirWord(p.dir, L)} {p.dir !== "HOLD" && <span className="font-normal text-ink-2">{wholePercent(p.conf)}</span>}
            </span>
          </li>
        ))}
      </ol>
      <Comment>{L("Yalnız yukarı ya da aşağı denilen anlar kaydedilir; kararsız kalınan anlar burada görünmez.", "Only moments with an up or down view are recorded; undecided moments don't appear here.")}</Comment>
    </div>
  );
}

// ── İşlem büyüklüğü ────────────────────────────────────────────────────────
export function PositionCalc({ slPoints, usdPerPoint, symbolNote }: { slPoints: number; usdPerPoint: number; symbolNote: string }) {
  const { L } = useNeuralLocale();
  const [balance, setBalance] = useState(10000);
  const [risk, setRisk] = useState(1);
  const riskUsd = (balance * risk) / 100;
  const lots = riskUsd / (slPoints * usdPerPoint);
  return (
    <div className="space-y-5">
      <label className="block text-[15px] text-ink-2">
        {L("Hesabındaki para ($)", "Money in your account ($)")}
        <input
          type="number"
          inputMode="numeric"
          min={0}
          step={500}
          value={balance}
          onChange={(e) => setBalance(Math.max(0, Number(e.target.value)))}
          className="mt-1.5 h-12 w-full rounded-2xl bg-well px-4 text-lg font-semibold tabular-nums text-ink"
        />
      </label>
      <label className="block text-[15px] text-ink-2">
        <span className="flex justify-between">
          {L("Kaybetmeyi göze aldığın pay", "Share you're willing to lose")}
          <b className="font-semibold tabular-nums text-ink">{L(`%${formatNumber(risk, 2)}`, `${formatNumber(risk, 2)}%`)}</b>
        </span>
        <input type="range" min={0.25} max={3} step={0.25} value={risk} onChange={(e) => setRisk(parseFloat(e.target.value))} className="mt-2 h-6 w-full accent-[rgb(var(--fx-brand))]" />
      </label>
      <dl className="grid grid-cols-3 gap-3 rounded-2xl bg-raised p-4">
        <Stat label={L("En fazla kayıp", "Most you'd lose")} value={`$${formatNumber(riskUsd, 0)}`} />
        <Stat label={L("Stop uzaklığı", "Stop distance")} value={`${formatNumber(slPoints, 2, 0)} ${L("puan", "pts")}`} />
        <Stat label={L("Bu riske denk", "Matches that risk")} value={`${formatNumber(lots, 2)} lot`} tone="text-warn" />
      </dl>
      <p className="text-sm leading-relaxed text-ink-2">{symbolNote}</p>
    </div>
  );
}

// ── Büyük yatırımcılar (COT) ───────────────────────────────────────────────
export function WhaleCotPanel({ pressure, specLongPct, specNet, commNet }: { pressure: number; label: string; specLongPct: number; specNet: number; commNet: number }) {
  const { L } = useNeuralLocale();
  const dir: Dir = pressure > 0.1 ? "BUY" : pressure < -0.1 ? "SELL" : "HOLD";
  const net = (n: number) => `${n >= 0 ? "+" : "−"}${formatNumber(Math.abs(n), 0)}`;
  return (
    <div>
      <p className="flex items-center gap-2 text-lg font-semibold">
        <DirIcon dir={dir} size={24} />
        {dir === "BUY"
          ? L("Baskı alış yönünde", "The pressure is on the buy side")
          : dir === "SELL"
            ? L("Baskı satış yönünde", "The pressure is on the sell side")
            : L("Alış ve satış dengede", "Buying and selling are balanced")}
      </p>
      <div className="relative mt-5 h-2 rounded-full bg-well" role="img" aria-label={L(`Baskı ${formatNumber(pressure)}, eksi 1 ile artı 1 arasında`, `Pressure ${formatNumber(pressure)}, between minus 1 and plus 1`)}>
        <span className="absolute left-1/2 top-0 h-full w-0.5 bg-ink-4" />
        <span className="absolute top-1/2 h-5 w-5 -translate-x-1/2 -translate-y-1/2 rounded-full border-4 border-panel bg-ink" style={{ left: `${Math.min(100, Math.max(0, (pressure + 1) * 50))}%` }} />
      </div>
      <div className="mt-2 flex justify-between text-sm text-ink-2" aria-hidden>
        <span>{L("Satış", "Selling")}</span>
        <span>{L("Alış", "Buying")}</span>
      </div>
      <dl className="mt-5 grid grid-cols-3 gap-3">
        <Stat label={L("Fonlarda alış payı", "Funds on the buy side")} value={wholePercent(specLongPct)} />
        <Stat label={L("Fonların net konumu", "Funds, net")} value={net(specNet)} />
        <Stat label={L("Şirketlerin net konumu", "Companies, net")} value={net(commNet)} />
      </dl>
      <Comment>{L("Haftada bir yayımlanan CFTC COT raporundan.", "From the weekly CFTC COT report.")}</Comment>
    </div>
  );
}

// ── Petrol: fiziksel piyasa ────────────────────────────────────────────────
export function OilIntelPanel({ regime, bias, conf, recession, bdti, bcti, storageMmBbl, vessels, physical }: {
  regime: string;
  bias: string;
  conf: number;
  recession: number;
  bdti: number | null;
  bcti: number | null;
  storageMmBbl: number | null;
  vessels: number | null;
  physical: number;
}) {
  const { L } = useNeuralLocale();
  const b = bias.toLowerCase();
  const dir: Dir = b.includes("bull") ? "BUY" : b.includes("bear") ? "SELL" : "HOLD";
  const n = (v: number | null) => (v === null ? "—" : formatNumber(v, 0));
  return (
    <div>
      <p className="flex items-center gap-2 text-lg font-semibold">
        <DirIcon dir={dir} size={24} />
        {L("Fiziksel piyasa", "Physical market")}: {dirWord(dir, L)} <span className="font-normal text-ink-2">{wholePercent(conf)}</span>
      </p>
      <p className="mt-1 text-[15px] text-ink-2">
        {regime.toLowerCase().includes("contango")
          ? L("İleri tarihli petrol bugünkünden pahalı (contango).", "Oil for later delivery costs more than today's (contango).")
          : regime.toLowerCase().includes("backward")
            ? L("Bugünkü petrol ileri tarihliden pahalı (backwardation).", "Today's oil costs more than later delivery (backwardation).")
            : regime.replace(/_/g, " ").toLowerCase()}
      </p>
      <dl className="mt-5 grid grid-cols-2 gap-4">
        <Stat label={L("Ham petrol tankeri endeksi (BDTI)", "Crude tanker index (BDTI)")} value={n(bdti)} />
        <Stat label={L("Ürün tankeri endeksi (BCTI)", "Product tanker index (BCTI)")} value={n(bcti)} />
        <Stat label={L("Denizde bekleyen petrol", "Oil waiting at sea")} value={storageMmBbl === null ? "—" : L(`${formatNumber(storageMmBbl, 1)} mn varil`, `${formatNumber(storageMmBbl, 1)}M barrels`)} />
        <Stat label={L("Durgunluk olasılığı", "Recession probability")} value={wholePercent(recession)} />
      </dl>
      <p className="mb-2 mt-5 flex justify-between text-[15px] text-ink-2">
        {L("Fiziksel piyasa puanı", "Physical market score")} <b className="font-semibold text-ink">{Math.round(physical)}/100</b>
      </p>
      <Meter pct={physical} />
      <Comment>
        {vessels !== null && L(`Şu an ${vessels} depo tankeri izleniyor. `, `${vessels} storage tankers are being tracked. `)}
        {L("Puan ve durgunluk olasılığı sistemin kendi tahminidir.", "The score and recession probability are the system's own estimates.")}
      </Comment>
      <Link href="/oil" className="mt-4 inline-flex h-11 items-center rounded-full bg-raised px-5 text-[15px] font-semibold hover:bg-overlay">
        {L("Gemi haritasını aç", "Open the ship map")}
      </Link>
    </div>
  );
}

// ── Kayıtlar ───────────────────────────────────────────────────────────────
export function CoreLog({ lines }: { lines: { t: string; msg: string }[] }) {
  return (
    <ul className="space-y-2 text-[15px]">
      {lines.map((l, i) => (
        <li key={`${l.t}-${i}`} className="flex gap-4">
          <span className="w-24 shrink-0 tabular-nums text-ink-2">{l.t}</span>
          <span>{l.msg}</span>
        </li>
      ))}
    </ul>
  );
}
