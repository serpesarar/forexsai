"use client";

/**
 * Mum Benzerlik Paneli — son N mumu geçmişteki görsel olarak en benzer N mumlarla otomatik eşleştirir ve
 * eşlerin SONRASINDA ne olduğunu gösterir. Benzerlik = oto-ölçekli grafikte her mumun açılış/yüksek/düşük/kapanış
 * konumu (gövde + fitil), fiyat düzeyinden ve hareketin yüzdesinden bağımsız.
 * Dürüstlük: geriye-dönük karne (reliability) her zaman yanında gösterilir; yön isabeti tabandan farksızdır.
 */

import { memo, useMemo, useState } from "react";

import { type LFn, useNeuralLocale } from "@/components/neural/i18n";
import { Choice, Details, LoadingRows, Panel, StateMessage } from "@/components/ui/PageShell";
import { type HorizonSummary, type NormCandle, type Reliability, type SimilarityMatch, useCandleSimilarity } from "@/lib/api/candleSimilarity";
import { formatNumber, wholePercent } from "@/lib/market/format";
import { formatPercent, marketName } from "@/lib/market/names";

export const TOOL_SYMBOLS = { NDX: "NDX.INDX", DAX: "GDAXI.INDX", XAUUSD: "XAUUSD", USOIL: "USOIL.FOREX" } as const;
const WINDOWS = [20, 30, 50, 75, 100, 150];
const TF_MIN = { "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240 } as const;
type Tf = keyof typeof TF_MIN;
const UP = "rgb(var(--fx-up))";
const DOWN = "rgb(var(--fx-down))";

export function spanLabel(minutes: number, L: LFn): string {
  if (minutes >= 1440) return L(`${formatNumber(minutes / 1440, 1, 0)} gün`, `${formatNumber(minutes / 1440, 1, 0)} day${minutes === 1440 ? "" : "s"}`);
  if (minutes >= 60) return L(`${formatNumber(minutes / 60, 1, 0)} saat`, `${formatNumber(minutes / 60, 1, 0)} hour${minutes === 60 ? "" : "s"}`);
  return L(`${minutes} dk`, `${minutes} min`);
}

const day = (iso: string, locale: string) => new Date(iso).toLocaleDateString(locale === "tr" ? "tr-TR" : "en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

// ─────────────────────────────── mum çizimi ───────────────────────────────
interface CandleChartProps {
  window: NormCandle[];
  future?: NormCandle[];
  height?: number;
  compact?: boolean;
}

const CandleChart = memo(function CandleChart({ window, future = [], height = 220, compact = false }: CandleChartProps) {
  const all = [...window, ...future];
  const lo = Math.min(...all.map((c) => c[2]));
  const hi = Math.max(...all.map((c) => c[1]));
  const W = 1000;
  const slot = W / Math.max(all.length, 1);
  const pad = compact ? 2 : 8;
  const y = (v: number) => pad + (1 - (v - lo) / (hi - lo || 1)) * (height - 2 * pad);
  const body = Math.max(slot * 0.62, 1);
  return (
    <svg viewBox={`0 0 ${W} ${height}`} preserveAspectRatio="none" aria-hidden className="w-full" style={{ height }}>
      {future.length > 0 && (
        <>
          <rect x={window.length * slot} y={0} width={future.length * slot} height={height} fill="rgb(var(--fx-line) / 0.07)" />
          <line x1={window.length * slot} x2={window.length * slot} y1={0} y2={height} stroke="#B8C2D4" strokeDasharray="6 6" strokeWidth={2} />
        </>
      )}
      {all.map(([o, h, l, c], i) => {
        const color = c >= o ? UP : DOWN;
        const x = i * slot + slot / 2;
        const isFuture = i >= window.length;
        return (
          <g key={i} opacity={isFuture ? 0.55 : 1}>
            <line x1={x} x2={x} y1={y(h)} y2={y(l)} stroke={color} strokeWidth={compact ? 1.5 : 2} vectorEffect="non-scaling-stroke" />
            <rect x={x - body / 2} y={Math.min(y(o), y(c))} width={body} height={Math.max(Math.abs(y(o) - y(c)), 1)} fill={color} />
          </g>
        );
      })}
    </svg>
  );
});

// ─────────────────────────────── alt bileşenler ───────────────────────────────
/** Eşlerin kaçı yukarı, kaçı aşağı gitti; çizgi piyasanın her zamanki oranı. */
function HorizonRow({ h, minutes }: { h: HorizonSummary; minutes: number }) {
  const { L, locale } = useNeuralLocale();
  if (h.up_pct === null) return null;
  const typical = h.hour_median_abs_pct ?? h.base_median_abs_pct;
  return (
    <li className="py-4">
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-4">
        <span className="text-[17px] font-medium">{L(`${spanLabel(minutes, L)} sonra`, `After ${spanLabel(minutes, L)}`)}</span>
        <span className="text-[15px]"><span className="text-up">{L(`${wholePercent(h.up_pct)} yukarı`, `${wholePercent(h.up_pct)} up`)}</span> · <span className="text-down">{L(`${wholePercent(100 - h.up_pct)} aşağı`, `${wholePercent(100 - h.up_pct)} down`)}</span></span>
      </div>
      <div className="relative">
        <div className="flex h-3 gap-0.5 overflow-hidden rounded-full"><div className="bg-up" style={{ width: `${h.up_pct}%` }} /><div className="flex-1 bg-down" /></div>
        <div className="absolute -inset-y-1 w-[3px] rounded-full bg-ink" style={{ left: `${h.base_up_pct}%` }} aria-hidden />
      </div>
      <p className="mt-2 text-[15px] leading-6 text-ink-2">
        {L(`Piyasa zaten her zaman ${wholePercent(h.base_up_pct)} yukarı gidiyor.`, `The market goes up ${wholePercent(h.base_up_pct)} of the time anyway.`)}
        {typical != null && L(` Bu saatlerde alışılmış oynama ${formatPercent(typical, locale === "tr")}.`, ` A typical move at this time is ${formatPercent(typical, locale === "tr")}.`)}
      </p>
    </li>
  );
}

function ReliabilityNote({ r }: { r?: Reliability | null }) {
  const { L } = useNeuralLocale();
  if (!r) return <p className="text-[16px] leading-7 text-ink-2">{L("Bu mum sayısı için geçmiş denemesi yapmadık. 50 ve 100 mumda sonuç var.", "We haven't tested this length. Results exist for 50 and 100 candles.")}</p>;
  const better = r.verdict === "tabanı aşıyor";
  const worse = r.verdict === "tabanın altında";
  return (
    <div className="text-[16px] leading-7">
      <p>
        {L(`${formatNumber(r.n_queries, 0)} kez denedik: benzer günlere bakarak yönü ${wholePercent(r.direction_hit_pct)} oranında bildik. Rastgele gün seçseydik ${wholePercent(r.random_neighbors_hit_pct)} olurdu.`,
          `We tested it ${formatNumber(r.n_queries, 0)} times: similar days got the direction right ${wholePercent(r.direction_hit_pct)} of the time. Random days would have got ${wholePercent(r.random_neighbors_hit_pct)}.`)}
      </p>
      <p className="font-semibold text-warn">
        {better ? L("Yani bu ayarda benzer günler biraz yardımcı olmuş.", "So similar days helped a little at this setting.")
          : worse ? L("Yani bu ayarda yön için rastgeleden bile kötü.", "So at this setting it's worse than random for direction.")
          : L("Yani yönü bilmekte rastgeleden farkı yok. Fikir versin diye bak, karar versin diye değil.", "So it's no better than random at direction. Look for ideas, not decisions.")}
      </p>
    </div>
  );
}

// ─────────────────────────────── ana panel ───────────────────────────────
export default function CandleSimilarityPanel({ initialSymbol = "NDX" }: { initialSymbol?: string }) {
  const { L, locale } = useNeuralLocale();
  const tr = locale === "tr";
  const [symbol, setSymbol] = useState(initialSymbol);
  const [tf, setTf] = useState<Tf>("1h");
  const [n, setN] = useState(50);
  const [sel, setSel] = useState(0);
  const { data, isLoading, error } = useCandleSimilarity(symbol, tf, n);

  const charted = useMemo(() => (data?.matches ?? []).filter((m): m is SimilarityMatch & { chart: NonNullable<SimilarityMatch["chart"]> } => !!m.chart), [data]);
  const active = charted[Math.min(sel, Math.max(charted.length - 1, 0))];
  const pick = <T,>(set: (v: T) => void) => (v: T) => { set(v); setSel(0); };
  const bars = data?.horizons_bars ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-x-6 gap-y-4">
        <Choice<string> label={L("Piyasa", "Market")} value={symbol} onChange={pick(setSymbol)} options={Object.entries(TOOL_SYMBOLS).map(([k, code]) => ({ value: k, label: marketName(code, tr) }))} />
        <Choice<Tf> label={L("Bir mum kaç dakika?", "One candle is")} value={tf} onChange={pick(setTf)} options={(Object.keys(TF_MIN) as Tf[]).map((k) => ({ value: k, label: spanLabel(TF_MIN[k], L) }))} />
        <Choice<number> label={L("Kaç mumluk şekil arayalım?", "How many candles to match?")} value={n} onChange={pick(setN)} options={WINDOWS.map((w) => ({ value: w, label: String(w) }))} />
      </div>

      {isLoading && <><p role="status" className="text-[16px] text-ink-2">{L("Eski günlere bakıyoruz, birkaç saniye sürebilir…", "Looking through past days, this can take a few seconds…")}</p><LoadingRows rows={4} /></>}
      {((error && !data) || data?.error) && <StateMessage mood="worried">{L("Şu an benzer gün bulamadık. Başka bir ayar dener misin?", "We couldn't find similar days right now. Try another setting?")}</StateMessage>}

      {data?.query && data.horizons && (
        <>
          <Panel className="p-5 md:p-6">
            <div className="grid gap-6 lg:grid-cols-2">
              <figure>
                <figcaption className="mb-3"><span className="font-display text-[22px] font-bold">{L("Şimdi", "Now")}</span><span className="block text-[15px] text-ink-2">{L(`Son ${n} mum`, `Last ${n} candles`)}</span></figcaption>
                <CandleChart window={data.query.chart} />
              </figure>
              {active && (
                <figure>
                  <figcaption className="mb-3"><span className="font-display text-[22px] font-bold">{day(active.end, locale)}</span><span className="block text-[15px] text-ink-2">{L("Kesik çizgiden sonrası, o gün devamında olan", "After the dashed line is what happened next")}</span></figcaption>
                  <CandleChart window={active.chart.window} future={active.chart.future} />
                </figure>
              )}
            </div>
            {charted.length > 1 && (
              <div className="mt-6">
                <p className="mb-3 text-[15px] text-ink-2">{L("Diğer benzer günler", "Other similar days")}</p>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
                  {charted.map((m, i) => {
                    const fwd = m.fwd_pct[String(bars[1])];
                    return (
                      <button key={m.rank} type="button" aria-pressed={i === sel} onClick={() => setSel(i)} className={`rounded-2xl p-3 text-left ${i === sel ? "bg-overlay" : "bg-well hover:bg-raised"}`}>
                        <CandleChart window={m.chart.window} future={m.chart.future} height={64} compact />
                        <span className="mt-2 block text-[14px]">{day(m.end, locale)}</span>
                        {fwd !== undefined && <span className={`text-[14px] ${fwd >= 0 ? "text-up" : "text-down"}`}>{fwd >= 0 ? L("sonra yükseldi", "then rose") : L("sonra düştü", "then fell")} {formatPercent(fwd, tr)}</span>}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </Panel>
          <div className="grid items-start gap-6 lg:grid-cols-2">
            <Panel title={L("Benzer günlerden sonra ne oldu?", "What happened after similar days?")} note={L(`${data.matches?.length ?? 0} güne baktık. Beyaz çizgi, piyasanın her zamanki oranı.`, `Across ${data.matches?.length ?? 0} days. The white line is the market's usual rate.`)}>
              <ul className="divide-y divide-line/[0.08] px-6 pb-3">
                {bars.map((b) => data.horizons?.[String(b)] && <HorizonRow key={b} h={data.horizons[String(b)]} minutes={b * TF_MIN[tf]} />)}
              </ul>
            </Panel>
            <Panel title={L("Buna ne kadar güvenmeli?", "How much should you trust this?")}><div className="px-6 pb-6 pt-2"><ReliabilityNote r={data.reliability} /></div></Panel>
          </div>
          <Details title={L("Benzerliği nasıl buluyoruz?", "How do we match?")}>
            <p className="max-w-3xl text-[16px] leading-7 text-ink-2">
              {L("Yalnız şekle bakıyoruz: her mumun gövdesi ve fitili grafikte nerede duruyorsa onu karşılaştırıyoruz. Fiyatın kaç olduğu ya da ne kadar oynadığı önemli değil.", "We only look at shape: where each candle's body and wick sit on the chart. The price level and the size of the move don't matter.")}
              {data.library && L(` ${day(data.library.start, locale)} gününden bu yana ${formatNumber(data.library.candidates, 0)} pencere tarandı.`, ` ${formatNumber(data.library.candidates, 0)} windows since ${day(data.library.start, locale)} were searched.`)} {data.note && L("Bilgi amaçlıdır: geçmiş denemelerde benzer günler yönü rastgele seçilen günlerden daha iyi bilmedi.", "For information only: in past tests, similar days were no better at calling direction than days picked at random.")}
            </p>
          </Details>
        </>
      )}
    </div>
  );
}
