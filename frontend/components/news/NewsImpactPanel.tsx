"use client";

/**
 * Haber–mum eşleştirme paneli: haberi seçili zaman dilimindeki mumun üstünde gösterir ve tepkinin olağana/beklenene göre
 * büyüklüğünü yazar. Sayılar ölçümdür; "fiyatlanmış olabilir" gibi notlar olasılıktır, kanıtlanmış neden değildir.
 */
import { memo, useEffect, useMemo, useRef, useState } from "react";
import { ExternalLink, Loader2 } from "lucide-react";

import { type NewsEvent, type NewsImportance, type ReactionWindow, useImpactCandles, useNewsReactions } from "@/lib/api/newsReactions";
import { candleFor, groupByCandle, NOTABLE } from "@/lib/chart/newsCandleMap";

import ImportanceFilter from "./ImportanceFilter";
import NewsImpactChart from "./NewsImpactChart";
import { IMPORTANCE, PENDING_COLOR, VERDICT_COLOR } from "./newsImpactStyle";

const SYMBOLS = [
  { key: "NDX.INDX", label: "NASDAQ" }, { key: "GDAXI.INDX", label: "DAX" }, { key: "XAUUSD", label: "Altın" }, { key: "USOIL.FOREX", label: "Petrol" },
];
/** Bar sayısı haber penceresini kapsar; servis en çok 14 gün geriye bakar. */
const DEFAULT_VISIBLE_BARS = 140;
const TIMEFRAMES: { key: string; label: string; bars: number; hours: number; visible?: number }[] = [
  { key: "1m", label: "1 dk", bars: 1500, hours: 24 }, { key: "5m", label: "5 dk", bars: 1000, hours: 72 },
  { key: "15m", label: "15 dk", bars: 700, hours: 168 }, { key: "30m", label: "30 dk", bars: 700, hours: 336 },
  { key: "1h", label: "1 sa", bars: 400, hours: 336 }, { key: "4h", label: "4 sa", bars: 300, hours: 336, visible: 90 }, { key: "1d", label: "1 gün", bars: 200, hours: 336, visible: 40 },
];
const STATUS_NOTE: Record<string, string> = {
  pending: "Tepki ölçülüyor: haberden sonra 15 dakika dolmadı.",
  closed: "Piyasa kapalıyken geldi; açılıştaki hareket bu habere bağlanamaz.",
  no_baseline: "Bu saat için kıyaslanacak yeterli geçmiş veri yok.",
};

const num = (v: number, digits = 1) => v.toFixed(digits).replace(".", ",");
const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}%${num(Math.abs(v), 2)}`;
const when = (ts: number) => new Date(ts * 1000).toLocaleString("tr-TR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });

function Measure({ label, w }: { label: string; w?: ReactionWindow | null }) {
  return (
    <div className="rounded bg-slate-800/60 px-2 py-1">
      <div className="text-[11px] text-slate-500">{label}</div>
      <div className="text-xs tabular-nums text-slate-200">{w ? <>{signed(w.move_pct)} <span className="text-slate-400">{num(w.ratio)}×</span></> : "—"}</div>
    </div>
  );
}

const EventCard = memo(function EventCard({ event, active, onSelect }: { event: NewsEvent; active: boolean; onSelect: (e: NewsEvent) => void }) {
  const r = event.reaction;
  return (
    <li data-event={event.id} className={`border-b border-white/5 px-4 py-3 last:border-0 ${active ? "bg-blue-500/10" : ""}`}>
      <div className="mb-1 flex flex-wrap items-center gap-2 text-[11px]">
        <span title={event.importance_reason} className={`rounded border px-1.5 py-0.5 font-semibold ${IMPORTANCE[event.importance].badge}`}>{IMPORTANCE[event.importance].label}</span>
        <span className="text-slate-300">{event.kind_label}</span>
        {r.status === "closed" ? <span className="ml-auto tabular-nums text-slate-500">{when(event.ts)}</span> : (
          <button type="button" onClick={() => onSelect(event)} className="ml-auto tabular-nums text-blue-300 hover:underline">{when(event.ts)} · mumu göster</button>
        )}
      </div>
      <p className="text-sm leading-snug text-slate-100">
        {event.url ? (
          <a href={event.url} target="_blank" rel="noreferrer noopener" className="hover:text-blue-300">{event.headline} <ExternalLink className="ml-0.5 inline h-3 w-3 opacity-50" /></a>
        ) : event.headline}{" "}
        {r.note && <strong className="font-semibold" style={{ color: r.verdict ? VERDICT_COLOR[r.verdict] : undefined }}>{r.note}</strong>}
      </p>
      <p className="mt-1 text-xs leading-relaxed text-slate-400">
        {r.explanation ?? STATUS_NOTE[r.status]} {event.surprise}
        {event.overlap > 0 && ` Aynı 15 dakikada ${event.overlap} önemli olay daha var; hareketin payı ayrılamaz.`}
      </p>
      {r.windows && (
        <div className="mt-2 grid grid-cols-4 gap-1.5">
          <Measure label="Önceki 1 sa" w={r.pre} /><Measure label="5 dk" w={r.windows["5"]} /><Measure label="15 dk" w={r.windows["15"]} /><Measure label="60 dk" w={r.windows["60"]} />
        </div>
      )}
      <p className="mt-1.5 text-[11px] text-slate-500">{event.source}{event.n_sources > 1 && ` · ${event.n_sources} kaynak`}</p>
      {event.also.length > 0 && (
        <details className="mt-1 text-[11px] text-slate-400">
          <summary className="cursor-pointer">Aynı olaydan {event.n_headlines - 1} başlık daha</summary>
          <ul className="mt-1 space-y-1">{event.also.map((a) => <li key={a.id}>{a.headline} <span className="text-slate-500">({a.source})</span></li>)}</ul>
        </details>
      )}
    </li>
  );
});

const LEGEND: { color: string; text: string }[] = [
  { color: VERDICT_COLOR.strong, text: "güçlü" }, { color: VERDICT_COLOR.priced_in, text: "zayıf / fiyatlanmış olabilir" },
  { color: VERDICT_COLOR.reversed, text: "geri alındı" }, { color: VERDICT_COLOR.usual, text: "olağan" }, { color: PENDING_COLOR, text: "ölçülüyor" },
];

export default function NewsImpactPanel() {
  const [symbol, setSymbol] = useState(SYMBOLS[0].key);
  const [tfKey, setTfKey] = useState("15m");
  const [importance, setImportance] = useState<NewsImportance>("high");
  const [notableOnly, setNotableOnly] = useState(false);
  const [candle, setCandle] = useState<number | null>(null);
  const list = useRef<HTMLUListElement>(null);
  const tf = TIMEFRAMES.find((t) => t.key === tfKey) ?? TIMEFRAMES[2];
  const candles = useImpactCandles(symbol, tf.key, tf.bars);
  const reactions = useNewsReactions(symbol, tf.hours, importance);

  const events = useMemo(() => (reactions.data?.events ?? []).filter((e) => !notableOnly || (e.reaction.verdict && NOTABLE.has(e.reaction.verdict))),
    [reactions.data, notableOnly]);
  const bars = useMemo(() => candles.data ?? [], [candles.data]);
  const groups = useMemo(() => groupByCandle(events, bars, tf.key), [events, bars, tf.key]);
  const shown = candle === null ? events : groups.get(candle) ?? [];

  useEffect(() => setCandle(null), [symbol, tfKey]);
  useEffect(() => { list.current?.scrollTo({ top: 0 }); }, [candle]);

  const span = `Son ${tf.hours >= 48 ? `${tf.hours / 24} gün` : `${tf.hours} saat`}`;
  const total = reactions.data?.truncated ? `${reactions.data.total} haberin en yeni ${reactions.data.events.length} tanesi` : `${events.length} haber`;
  const heading = candle !== null ? `${when(candle)} mumu: ${shown.length} haber` : reactions.data ? `${span}: ${total}` : span;
  const selectEvent = (e: NewsEvent) => setCandle(candleFor(e.ts, bars, tf.key));
  const button = (on: boolean) => `rounded px-2 py-1 text-xs ${on ? "bg-blue-600 text-white" : "bg-slate-800 text-slate-300 hover:bg-slate-700"}`;

  return (
    <section className="rounded-xl border border-white/10 bg-slate-900/60">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-white/10 p-3">
        <div role="group" aria-label="Sembol" className="flex gap-1">{SYMBOLS.map((s) => <button key={s.key} type="button" aria-pressed={s.key === symbol} onClick={() => setSymbol(s.key)} className={button(s.key === symbol)}>{s.label}</button>)}</div>
        <div role="group" aria-label="Zaman dilimi" className="flex flex-wrap gap-1">{TIMEFRAMES.map((t) => <button key={t.key} type="button" aria-pressed={t.key === tfKey} onClick={() => setTfKey(t.key)} className={button(t.key === tfKey)}>{t.label}</button>)}</div>
        <ImportanceFilter value={importance} onChange={(v) => { setImportance(v); setCandle(null); }} />
        <label className="flex items-center gap-1.5 text-xs text-slate-300">
          <input type="checkbox" checked={notableOnly} onChange={(e) => { setNotableOnly(e.target.checked); setCandle(null); }} /> Yalnız olağan dışı tepkiler
        </label>
      </header>
      <div className="grid xl:grid-cols-[3fr_2fr]">
        <div className="min-w-0 p-3">
          <div className="relative">
            <NewsImpactChart candles={bars} groups={groups} selected={candle} viewKey={`${symbol}|${tf.key}`} visibleBars={tf.visible ?? DEFAULT_VISIBLE_BARS} onSelect={setCandle} />
            {candles.isLoading && <p className="absolute inset-0 flex items-center justify-center gap-2 text-sm text-slate-400"><Loader2 className="h-4 w-4 animate-spin" /> Grafik yükleniyor</p>}
            {candles.isError && <p className="absolute inset-0 flex items-center justify-center text-sm text-red-300">Grafik verisi alınamadı.</p>}
            {candles.data?.length === 0 && <p className="absolute inset-0 flex items-center justify-center text-sm text-slate-500">Bu zaman diliminde mum yok.</p>}
          </div>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-slate-400">
            {LEGEND.map((l) => <span key={l.text} className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full" style={{ background: l.color }} />{l.text}</span>)}
          </div>
        </div>
        <div className="min-w-0 border-t border-white/10 xl:border-l xl:border-t-0">
          <div className="flex items-center gap-2 border-b border-white/10 px-4 py-2 text-xs text-slate-300">
            {heading}
            {candle !== null && <button type="button" onClick={() => setCandle(null)} className="ml-auto text-blue-300 hover:underline">Tüm haberler</button>}
          </div>
          {reactions.isLoading ? (
            <p className="flex items-center justify-center gap-2 p-10 text-sm text-slate-400"><Loader2 className="h-4 w-4 animate-spin" /> Tepkiler ölçülüyor</p>
          ) : reactions.isError ? (
            <p className="p-10 text-center text-sm text-red-300">Haber tepkileri alınamadı.</p>
          ) : shown.length === 0 ? (
            <p className="p-10 text-center text-sm text-slate-500">{candle !== null ? "Bu mumda bu filtreye uyan haber yok." : "Bu filtreye uyan haber yok."}</p>
          ) : (
            <ul ref={list} className="max-h-[520px] overflow-y-auto">{shown.map((e) => <EventCard key={e.id} event={e} active={candle !== null} onSelect={selectEvent} />)}</ul>
          )}
        </div>
      </div>
      <p className="border-t border-white/10 p-3 text-[11px] leading-relaxed text-slate-500">
        &quot;×&quot; hareketin, aynı saatin önceki 28 gündeki olağan hareketine oranıdır. Güçlü hareket habersiz de yaklaşık 20&apos;de 1 görülür. Notlar olasılıktır; başka bir gelişme de mumu oynatmış olabilir. İşlem sinyali değildir.
      </p>
    </section>
  );
}
