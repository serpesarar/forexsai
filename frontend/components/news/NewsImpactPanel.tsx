"use client";

/**
 * Haber–mum eşleştirme paneli: haberi seçili zaman dilimindeki mumun üstünde gösterir ve tepkinin olağana/beklenene göre
 * büyüklüğünü yazar. Sayılar ölçümdür; "fiyatlanmış olabilir" gibi notlar olasılıktır, kanıtlanmış neden değildir.
 */
import { memo, useEffect, useMemo, useRef, useState } from "react";
import { ExternalLink } from "lucide-react";

import { type LFn, useNeuralLocale } from "@/components/neural/i18n";
import { Details, LoadingRows, Pills } from "@/components/ui/PageShell";
import { type NewsEvent, type NewsImportance, type ReactionWindow, useImpactCandles, useNewsReactions } from "@/lib/api/newsReactions";
import { candleFor, groupByCandle, NOTABLE } from "@/lib/chart/newsCandleMap";
import { formatNumber } from "@/lib/market/format";
import { formatPercent, marketName, SIGNAL_PAGES } from "@/lib/market/names";
import { explanationText, kindText, noteText, sourceText, surpriseText } from "@/lib/market/newsText";

import ImportanceFilter from "./ImportanceFilter";
import NewsImpactChart from "./NewsImpactChart";
import { IMPORTANCE, PENDING_COLOR, VERDICT_COLOR } from "./newsImpactStyle";

/** Bar sayısı haber penceresini kapsar; servis en çok 14 gün geriye bakar. */
const DEFAULT_VISIBLE_BARS = 140;
type Bi = [tr: string, en: string];
const TIMEFRAMES: { key: string; label: Bi; bars: number; hours: number; visible?: number }[] = [
  { key: "1m", label: ["1 dk", "1 min"], bars: 1500, hours: 24 }, { key: "5m", label: ["5 dk", "5 min"], bars: 1000, hours: 72 },
  { key: "15m", label: ["15 dk", "15 min"], bars: 700, hours: 168 }, { key: "30m", label: ["30 dk", "30 min"], bars: 700, hours: 336 },
  { key: "1h", label: ["1 saat", "1 hour"], bars: 400, hours: 336 }, { key: "4h", label: ["4 saat", "4 hours"], bars: 300, hours: 336, visible: 90 }, { key: "1d", label: ["1 gün", "1 day"], bars: 200, hours: 336, visible: 40 },
];
const STATUS_NOTE: Record<string, Bi> = {
  pending: ["Tepkiyi ölçüyoruz: haberin üzerinden 15 dakika geçmedi.", "Still measuring: less than 15 minutes have passed."],
  closed: ["Piyasa kapalıyken geldi; açılıştaki hareketi bu habere bağlayamayız.", "It came while the market was closed, so the move at the open can't be pinned on it."],
  no_baseline: ["Bu saat için kıyaslayacak yeterli geçmiş yok.", "Not enough history for this time of day."],
};

const when = (ts: number, locale: string) => new Date(ts * 1000).toLocaleString(locale === "tr" ? "tr-TR" : "en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

/** "Haberden sonraki 15 dakikada %0,42 düştü, her zamankinin 3,1 katı." */
function moveSentence(w: ReactionWindow, minutes: number, L: LFn, tr: boolean): string {
  const size = formatPercent(w.move_pct, tr);
  const times = formatNumber(w.ratio, 1);
  return w.move_pct === 0
    ? L(`Haberden sonraki ${minutes} dakikada fiyat yerinde kaldı.`, `The price didn't move in the ${minutes} minutes after.`)
    : L(`Haberden sonraki ${minutes} dakikada ${size} ${w.move_pct > 0 ? "yükseldi" : "düştü"}, her zamankinin ${times} katı.`, `It ${w.move_pct > 0 ? "rose" : "fell"} ${size} in the ${minutes} minutes after, ${times} times the usual.`);
}

const EventCard = memo(function EventCard({ event, active, onSelect }: { event: NewsEvent; active: boolean; onSelect: (e: NewsEvent) => void }) {
  const { L, locale } = useNeuralLocale();
  const tr = locale === "tr";
  const r = event.reaction;
  const rows: [string, ReactionWindow | null | undefined][] = r.windows ? [[L("Önceki 1 saat", "Hour before"), r.pre], [L("5 dakika", "5 minutes"), r.windows["5"]], [L("15 dakika", "15 minutes"), r.windows["15"]], [L("60 dakika", "60 minutes"), r.windows["60"]]] : [];
  const main = r.windows?.["15"];
  return (
    <li data-event={event.id} className={`rounded-2xl px-4 py-4 ${active ? "bg-raised" : ""}`}>
      <p className="mb-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[14px] text-ink-2">
        <span title={tr ? event.importance_reason : IMPORTANCE[event.importance].hint[1]} className={`rounded-full px-2.5 py-0.5 font-semibold ${IMPORTANCE[event.importance].badge}`}>{L(...IMPORTANCE[event.importance].label)}</span>
        <span>{kindText(event, tr)}</span>
        <time className="ml-auto">{when(event.ts, locale)}</time>
      </p>
      <p className="text-[17px] font-medium leading-6" lang="en">
        {event.url ? <a href={event.url} target="_blank" rel="noreferrer noopener" className="hover:underline hover:underline-offset-4">{event.headline} <ExternalLink size={14} className="ml-0.5 inline text-ink-2" aria-label={L("yeni sekmede açılır", "opens in a new tab")} /></a> : event.headline}
      </p>
      {main && <p className="mt-1.5 text-[15px] leading-6">{moveSentence(main, 15, L, tr)}</p>}
      <p className="mt-1 text-[15px] leading-6 text-ink-2">
        {r.note && <strong className="font-semibold" style={{ color: r.verdict ? VERDICT_COLOR[r.verdict] : undefined }}>{noteText(r, tr)} </strong>}
        {explanationText(r, tr) ?? (STATUS_NOTE[r.status] && L(...STATUS_NOTE[r.status]))} {surpriseText(event.surprise, tr)}
        {event.overlap > 0 && L(` Aynı 15 dakikada ${event.overlap} önemli olay daha oldu; payları ayıramayız.`, ` ${event.overlap} more important events happened in the same 15 minutes, so we can't separate them.`)}
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[15px]">
        {r.status !== "closed" && !active && <button type="button" onClick={() => onSelect(event)} className="min-h-[40px] font-semibold text-brand hover:underline">{L("Grafikte göster", "Show on chart")}</button>}
        <span className="text-ink-2">{sourceText(event.source, tr)}{event.n_sources > 1 && L(` ve ${event.n_sources - 1} kaynak daha`, ` and ${event.n_sources - 1} more`)}</span>
      </div>
      {(rows.length > 0 || event.also.length > 0) && (
        <details className="mt-1 text-[15px] text-ink-2">
          <summary className="flex min-h-[40px] cursor-pointer items-center hover:text-ink">{L("Ayrıntılar", "Details")}</summary>
          <dl className="grid grid-cols-2 gap-x-6 gap-y-2 pb-2">
            {rows.map(([label, w]) => (
              <div key={label}><dt>{label}</dt><dd className="tabular-nums text-ink">{w ? <>{w.move_pct > 0 ? "+" : w.move_pct < 0 ? "−" : ""}{formatPercent(w.move_pct, tr)} · {formatNumber(w.ratio, 1)}×</> : "—"}</dd></div>
            ))}
          </dl>
          {event.also.length > 0 && <ul className="space-y-1">{event.also.map((a) => <li key={a.id}><span lang="en">{a.headline}</span> ({sourceText(a.source, tr)})</li>)}</ul>}
        </details>
      )}
    </li>
  );
});

const LEGEND: { color: string; text: Bi }[] = [
  { color: VERDICT_COLOR.strong, text: ["Beklenenden güçlü", "Stronger than usual"] }, { color: VERDICT_COLOR.priced_in, text: ["Zayıf", "Weak"] },
  { color: VERDICT_COLOR.reversed, text: ["Geri alındı", "Reversed"] }, { color: VERDICT_COLOR.usual, text: ["Olağan", "Usual"] }, { color: PENDING_COLOR, text: ["Ölçülüyor", "Measuring"] },
];

export default function NewsImpactPanel() {
  const { L, locale } = useNeuralLocale();
  const [symbol, setSymbol] = useState<string>(SIGNAL_PAGES[0].symbol);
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

  const span = tf.hours >= 48 ? L(`Son ${tf.hours / 24} gün`, `Last ${tf.hours / 24} days`) : L(`Son ${tf.hours} saat`, `Last ${tf.hours} hours`);
  const heading = candle !== null ? when(candle, locale) : span;
  const total = !reactions.data ? "" : candle === null && reactions.data.truncated
    ? L(`${reactions.data.total} haberin en yeni ${reactions.data.events.length} tanesi`, `Newest ${reactions.data.events.length} of ${reactions.data.total} stories`)
    : L(`${shown.length} haber`, `${shown.length} ${shown.length === 1 ? "story" : "stories"}`);
  const selectEvent = (e: NewsEvent) => setCandle(candleFor(e.ts, bars, tf.key));
  const chartNote = candles.isLoading ? L("Grafik geliyor…", "Loading the chart…") : candles.isError ? L("Grafiği şu an alamadık.", "We couldn't load the chart.") : candles.data?.length === 0 ? L("Bu zaman diliminde veri yok.", "No data for this timeframe.") : null;
  const empty = reactions.isError ? L("Haber tepkilerini şu an alamadık.", "We couldn't load the reactions.") : L("Bu seçime uyan haber yok.", "Nothing matches this selection.");

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        <Pills<string> label={L("Piyasa", "Market")} value={symbol} onChange={setSymbol} options={SIGNAL_PAGES.map((p) => ({ value: p.symbol, label: marketName(p.symbol, locale === "tr") }))} />
        <Pills<string> label={L("Zaman dilimi", "Timeframe")} value={tfKey} onChange={setTfKey} options={TIMEFRAMES.map((t) => ({ value: t.key, label: L(...t.label) }))} />
        <ImportanceFilter value={importance} onChange={(v) => { setImportance(v); setCandle(null); }} />
        <label className="flex min-h-[44px] items-center gap-2.5 px-2 text-[15px]">
          <input type="checkbox" className="h-5 w-5 accent-[rgb(var(--fx-brand))]" checked={notableOnly} onChange={(e) => { setNotableOnly(e.target.checked); setCandle(null); }} /> {L("Yalnız fiyatı oynatanlar", "Only ones that moved the price")}
        </label>
      </div>
      <div className="grid gap-5 xl:grid-cols-[3fr_2fr]">
        <section className="min-w-0 self-start rounded-3xl bg-panel p-4 xl:sticky xl:top-24" aria-label={L("Grafik", "Chart")}>
          <div className="relative">
            <NewsImpactChart candles={bars} groups={groups} selected={candle} viewKey={`${symbol}|${tf.key}`} visibleBars={tf.visible ?? DEFAULT_VISIBLE_BARS} onSelect={setCandle} />
            {chartNote && <p role="status" className="absolute inset-0 flex items-center justify-center text-[16px] text-ink-2">{chartNote}</p>}
          </div>
          <ul className="flex flex-wrap gap-x-5 gap-y-1 px-2 pb-1 pt-3 text-[14px] text-ink-2">
            {LEGEND.map((l) => <li key={l.text[0]} className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full" style={{ background: l.color }} aria-hidden />{L(...l.text)}</li>)}
          </ul>
        </section>
        <section className="min-w-0 rounded-3xl bg-panel p-2">
          <div className="flex min-h-[60px] flex-wrap items-center gap-x-3 px-4">
            <h2 className="font-display !text-[22px] !font-bold">{heading}</h2>
            <span className="text-[15px] text-ink-2" role="status">{total}</span>
            {candle !== null && <button type="button" onClick={() => setCandle(null)} className="ml-auto min-h-[44px] text-[15px] font-semibold text-brand hover:underline">{L("Hepsini göster", "Show all")}</button>}
          </div>
          {reactions.isLoading ? <div className="p-3"><LoadingRows rows={4} /></div>
            : reactions.isError || shown.length === 0 ? <p className="p-10 text-center text-[16px] text-ink-2">{empty}</p>
            : <ul ref={list} tabIndex={0} aria-label={heading} className="max-h-[720px] overflow-y-auto">{shown.map((e) => <EventCard key={e.id} event={e} active={candle !== null} onSelect={selectEvent} />)}</ul>}
        </section>
      </div>
      <Details title={L("Bu sayılar ne anlatıyor?", "What do these numbers mean?")}>
        <p className="max-w-3xl text-[16px] leading-7 text-ink-2">
          {L("Fiyatın habere verdiği tepkiyi, aynı saatin önceki 28 gündeki olağan hareketiyle kıyaslıyoruz. Haber olmadan da yaklaşık 20 seferde 1 güçlü hareket görülür. Yani büyük bir hareketin nedeni bu haber olabilir de olmayabilir de; bu bir al ya da sat işareti değil.",
            "We compare the reaction with the usual move at the same time of day over the previous 28 days. Strong moves also happen without news about 1 time in 20. So a big move may or may not be down to the story; it isn't a buy or sell signal.")}
        </p>
      </Details>
    </div>
  );
}
