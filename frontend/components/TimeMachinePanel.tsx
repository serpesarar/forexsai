"use client";

/**
 * Zaman Makinesi Paneli — bir işlem planının (yön, stop, hedef, ufuk) olasılıkları ve ufuk-sonu fiyat aralığı.
 * Yöntem: day-trader-skill / trader-timemachine (MIT) — son 60 seansın aynı gün-saatindeki 5 dk mumlarından simülasyon.
 * Dürüstlük: kendi kalibrasyon karnesi yanında gösterilir (TM-01: olasılık meyilleri tabanı geçmedi; %90 aralık tuttu).
 */

import { useState } from "react";
import { BellPlus } from "lucide-react";
import Link from "next/link";

import { type LFn, useNeuralLocale } from "@/components/neural/i18n";
import { Choice, Details, LoadingRows, Panel, SECONDARY, StateMessage } from "@/components/ui/PageShell";
import { useCreatePlanAlerts } from "@/lib/api/alerts";
import { type TimeMachineResult, type TmTimeframe, type TradeSide, type VolRegime, useTimeMachine, useTimeMachineCalibration } from "@/lib/api/timeMachine";
import { formatNumber, formatQuote, wholePercent } from "@/lib/market/format";
import { marketName } from "@/lib/market/names";
import { spanLabel, TOOL_SYMBOLS } from "./CandleSimilarityPanel";

const STOP_ATRS = [0.5, 1, 1.5, 2, 3];
const TARGET_RS = [1, 1.5, 2, 3];
const TF_MINUTES: Record<TmTimeframe, number> = { "5m": 5, "15m": 15, "1h": 60 };
/** Ufuk dakika cinsinden; bar sayısı seçilen zaman dilimine göre hesaplanır (API tavanı 287 bar). */
const HORIZONS = [60, 120, 240, 480, 1440];
const MAX_BARS = 287;

const REGIME: Record<VolRegime["label"], [string, string]> = {
  calm: ["Piyasa şu an sakin.", "The market is calm right now."], normal: ["Piyasa şu an olağan hızında.", "The market is moving at its usual pace."],
  elevated: ["Piyasa şu an biraz hareketli.", "The market is a bit lively right now."], high: ["Piyasa şu an çok hareketli.", "The market is very lively right now."],
};

/** Üç sonuç: hedef, stop, ikisi de değil. Adı ve yüzdesi yazılı; yalnız renge güvenmez. */
function Odds({ mc, L }: { mc: TimeMachineResult["mc"]; L: LFn }) {
  const rows = [
    { v: mc.p_target, bar: "bg-up", text: L("Önce hedefe varır", "Reaches the target first") },
    { v: mc.p_stop, bar: "bg-down", text: L("Önce stopa takılır", "Hits the stop first") },
    { v: mc.p_neither, bar: "bg-ink-4", text: L("İkisine de değmez", "Reaches neither") },
  ];
  return (
    <ul className="space-y-4">
      {rows.map((r) => (
        <li key={r.bar}>
          <p className="mb-1.5 flex items-baseline justify-between gap-3 text-[17px]"><span>{r.text}</span><span className="font-display text-[24px] font-bold">{wholePercent(r.v * 100)}</span></p>
          <div className="h-3 overflow-hidden rounded-full bg-well"><div className={`h-full rounded-full ${r.bar}`} style={{ width: `${r.v * 100}%` }} /></div>
        </li>
      ))}
    </ul>
  );
}

function FanChart({ bands, entry, stop, target }: { bands: number[][]; entry: number; stop: number; target: number }) {
  const W = 1000, H = 200, pad = 10;
  const all = bands.flat().concat([stop, target, entry]);
  const lo = Math.min(...all), hi = Math.max(...all);
  const x = (i: number) => (i / Math.max(bands.length - 1, 1)) * W;
  const y = (v: number) => pad + (1 - (v - lo) / (hi - lo || 1)) * (H - 2 * pad);
  const area = (a: number, b: number) =>
    bands.map((r, i) => `${x(i)},${y(r[a])}`).join(" ") + " " + bands.map((r, i) => `${x(i)},${y(r[b])}`).reverse().join(" ");
  const line = (v: number, color: string, dash = "") => <line x1={0} x2={W} y1={y(v)} y2={y(v)} stroke={color} strokeWidth={2} strokeDasharray={dash} vectorEffect="non-scaling-stroke" />;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden className="w-full" style={{ height: H }}>
      <polygon points={area(0, 4)} fill="rgb(var(--fx-info) / 0.16)" />
      <polygon points={area(1, 3)} fill="rgb(var(--fx-info) / 0.3)" />
      <polyline points={bands.map((r, i) => `${x(i)},${y(r[2])}`).join(" ")} fill="none" stroke="rgb(var(--fx-info))" strokeWidth={2} vectorEffect="non-scaling-stroke" />
      {line(target, "rgb(var(--fx-up))", "8 6")}
      {line(stop, "rgb(var(--fx-down))", "8 6")}
      {line(entry, "#D6C6CF")}
    </svg>
  );
}

/** Planın stop + hedef + ufuk-sonu zaman alarmlarını kurar (repo trader-alerts `add --from-plan`). */
function PlanAlertButton({ symbol, data, horizonMin }: { symbol: string; data: TimeMachineResult; horizonMin: number }) {
  const { L } = useNeuralLocale();
  const create = useCreatePlanAlerts();
  const { side, entry, stop, target } = data.plan;
  return (
    <div className="mt-6">
      <button type="button" onClick={() => create.mutate({ symbol, side, entry, stop, target, horizon_min: horizonMin })} disabled={create.isPending} className={SECONDARY}>
        <BellPlus size={20} aria-hidden /> {create.isPending ? L("Kuruluyor…", "Saving…") : L("Bu fiyatlara alarm kur", "Set alerts for these prices")}
      </button>
      <p role="status" className="mt-2 text-[15px]">
        {create.isSuccess && <Link href="/alerts" className="text-up underline underline-offset-4">{L(`${create.data.created.length} alarm kuruldu, gör`, `${create.data.created.length} alerts set, view them`)}</Link>}
        {create.error && <span className="text-down">{L("Alarm kurulamadı:", "Couldn't set the alerts:")} {(create.error as Error).message}</span>}
      </p>
    </div>
  );
}

function TrackRecord() {
  const { L } = useNeuralLocale();
  const { data } = useTimeMachineCalibration();
  const p = data?.olasilik?.tum;
  const r = data?.aralik?.tum;
  if (!p || !r) return null;
  const beats = p.brier <= p.brier_iklim;
  return (
    <>
      <p>{L(`Fiyat aralığı: “%90 içinde kalır” dediğimizde gerçekte ${wholePercent(r["kapsama90_%"] ?? 0)} içinde kaldı (${formatNumber(r.n, 0)} deneme).`, `Price range: when we said 90% inside, it stayed inside ${wholePercent(r["kapsama90_%"] ?? 0)} of the time (${formatNumber(r.n, 0)} tests).`)}</p>
      <p>{beats ? L("Hedef ve stop olasılıkları, geçmiş ortalamaya bakmaktan biraz daha iyi çıktı.", "The target and stop odds did slightly better than simply using the historical average.") : L("Hedef ve stop olasılıkları, geçmiş ortalamaya bakmaktan daha iyi çıkmadı.", "The target and stop odds did no better than simply using the historical average.")} {L("Yönü bilmez.", "It doesn't know the direction.")}</p>
    </>
  );
}

export default function TimeMachinePanel({ initialSymbol = "NDX" }: { initialSymbol?: string }) {
  const { L, locale } = useNeuralLocale();
  const [symbol, setSymbol] = useState(initialSymbol);
  const [side, setSide] = useState<TradeSide>("buy");
  const [stopAtr, setStopAtr] = useState(1);
  const [targetR, setTargetR] = useState(1);
  const [horizonMin, setHorizonMin] = useState(240);
  const [tf, setTf] = useState<TmTimeframe>("5m");
  const bars = Math.min(MAX_BARS, Math.max(1, Math.round(horizonMin / TF_MINUTES[tf])));
  const { data, isLoading, error } = useTimeMachine({ symbol, side, stopAtr, targetR, bars, tf });
  const span = spanLabel(horizonMin, L);

  return (
    <section>
      <h2 className="font-display !text-[30px] !font-bold !leading-tight md:!text-[38px]">{L("Aklında bir plan mı var?", "Got a plan in mind?")}</h2>
      <p className="mb-6 mt-2 max-w-2xl text-[17px] leading-7 text-ink-2">{L("Yönü, hedefi ve süreyi seç; son 60 günün aynı saatlerine bakıp ne kadar olası olduğunu söyleyelim.", "Pick a direction, target and time. We'll check the same hours over the last 60 sessions and tell you how likely it is.")}</p>
      <div className="mb-6 flex flex-wrap gap-x-6 gap-y-4">
        <Choice<string> label={L("Piyasa", "Market")} value={symbol} onChange={setSymbol} options={Object.entries(TOOL_SYMBOLS).map(([k, code]) => ({ value: k, label: marketName(code, locale === "tr") }))} />
        <Choice<TradeSide> label={L("Ne bekliyorsun?", "What do you expect?")} value={side} onChange={setSide} options={[{ value: "buy", label: L("Yükselir", "It rises") }, { value: "sell", label: L("Düşer", "It falls") }]} />
        <Choice<number> label={L("Ne kadar sürede?", "Over how long?")} value={horizonMin} onChange={setHorizonMin} options={HORIZONS.map((m) => ({ value: m, label: spanLabel(m, L) }))} />
        <Choice<number> label={L("Hedef, stopun kaç katı uzakta?", "Target, in multiples of the stop")} value={targetR} onChange={setTargetR} options={TARGET_RS.map((v) => ({ value: v, label: `${formatNumber(v, 1, 0)}×` }))} />
        <Choice<number> label={L("Stop ne kadar uzakta? (ortalama mum boyu)", "Stop distance (average candle sizes)")} value={stopAtr} onChange={setStopAtr} options={STOP_ATRS.map((v) => ({ value: v, label: `${formatNumber(v, 1, 0)}×` }))} />
        <Choice<TmTimeframe> label={L("Bir mum kaç dakika?", "One candle is")} value={tf} onChange={setTf} options={(Object.keys(TF_MINUTES) as TmTimeframe[]).map((k) => ({ value: k, label: spanLabel(TF_MINUTES[k], L) }))} />
      </div>

      {isLoading && <LoadingRows rows={3} />}
      {error && !data && <StateMessage mood="worried">{L("Bunu şu an hesaplayamadık. Birazdan yeniden dener misin?", "We couldn't work this out right now. Try again in a moment?")}</StateMessage>}
      {data && (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-2">
            <Panel title={L(`${span} içinde ne olur?`, `What happens within ${span}?`)}>
              <div className="p-6 pt-4"><Odds mc={data.mc} L={L} /><PlanAlertButton symbol={symbol} data={data} horizonMin={horizonMin} /></div>
            </Panel>
            <Panel title={L("Fiyat nerelerde gezer?", "Where might the price roam?")} note={L(`10 seferin 9'unda ${formatQuote(data.mc.p5_close)} ile ${formatQuote(data.mc.p95_close)} arasında kalır.`, `9 times out of 10 it ends between ${formatQuote(data.mc.p5_close)} and ${formatQuote(data.mc.p95_close)}.`)}>
              <div className="p-6 pt-4">
                <FanChart bands={data.mc.bands} entry={data.plan.entry} stop={data.plan.stop} target={data.plan.target} />
                <dl className="mt-4 grid grid-cols-3 gap-3 text-[15px]">
                  <div><dt className="text-up">{L("Hedef", "Target")}</dt><dd className="text-[17px] font-semibold tabular-nums">{formatQuote(data.plan.target)}</dd></div>
                  <div><dt className="text-ink-2">{L("Şimdi", "Now")}</dt><dd className="text-[17px] font-semibold tabular-nums">{formatQuote(data.plan.entry)}</dd></div>
                  <div><dt className="text-down">Stop</dt><dd className="text-[17px] font-semibold tabular-nums">{formatQuote(data.plan.stop)}</dd></div>
                </dl>
                {data.vol_regime && <p className="mt-4 text-[15px] text-ink-2">{L(...REGIME[data.vol_regime.label])}</p>}
              </div>
            </Panel>
          </div>
          <Details title={L("Nasıl hesapladık, ne kadar tutuyor?", "How did we work it out, and how well does it hold up?")}>
            <div className="max-w-3xl space-y-3 text-[16px] leading-7 text-ink-2">
              <p>{L(`Son ${data.plan.pool_sessions} seansın aynı saatlerinden ${formatNumber(data.mc.replays, 0)} olası yol türettik.`, `We built ${formatNumber(data.mc.replays, 0)} possible paths from the same hours of the last ${data.plan.pool_sessions} sessions.`)}</p>
              <p>{L(`Aynı planla geçmişte ${data.history.trades} kez girilseydi: ${data.history.target} kez hedef, ${data.history.stop} kez stop, ${data.history.close} kez ikisi de değil.`, `Entering the same plan ${data.history.trades} times in the past: ${data.history.target} targets, ${data.history.stop} stops, ${data.history.close} neither.`)}</p>
              <TrackRecord />
              {data.notes.map((n) => <p key={n}>{n}</p>)}
            </div>
          </Details>
        </div>
      )}
    </section>
  );
}
