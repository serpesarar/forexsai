"use client";

import { memo, useState } from "react";

import { type LFn, useNeuralLocale } from "@/components/neural/i18n";
import { Details, FIELD, LoadingRows, Panel, Pills, StateMessage } from "@/components/ui/PageShell";
import { NOM_GEOMETRIES, NOM_HORIZONS, type NomCalSide, type NomContext, type NomHorizon, type NomSide, useNomCalibration, useNomProbability } from "@/lib/api/nom";
import { formatNumber, formatQuote } from "@/lib/market/format";

const LADDER_SPAN_ATR = 3;
const HORIZON: Record<NomHorizon, [string, string]> = { "15m": ["15 dakika", "15 minutes"], "1h": ["1 saat", "1 hour"], "4h": ["4 saat", "4 hours"], session: ["Gün sonuna kadar", "Until the close"] };
const TF: Record<string, [string, string]> = { M5: ["5 dakika", "5 minutes"], M15: ["15 dakika", "15 minutes"], H1: ["1 saat", "1 hour"], H4: ["4 saat", "4 hours"], D1: ["1 gün", "1 day"] };

function usePct() {
  const { locale } = useNeuralLocale();
  return (x: number | null | undefined, d = 1) => (x == null ? "—" : locale === "tr" ? `%${formatNumber(100 * x, d)}` : `${formatNumber(100 * x, d)}%`);
}

function headline(durum: string, L: LFn): string {
  if (durum === "LONG") return L("Model yukarı planı daha olası buluyor", "The model finds the upward plan more likely");
  if (durum === "SHORT") return L("Model aşağı planı daha olası buluyor", "The model finds the downward plan more likely");
  return L("Öne çıkan bir taraf yok", "Neither side stands out");
}

/** Modelin girdi adları; servis yalnız Türkçesini yollar. */
const FEATURE_EN: Record<string, string> = {
  ny_mod_sin: "time of day",
  ny_mod_cos: "time of day",
  session_phase: "part of the session",
  min_to_cash_close: "time to the market close",
  min_since_cash_open: "time since the market open",
  rv30_ratio: "swings in the last 30 minutes",
  rv120_ratio: "swings in the last 2 hours",
  M15_atr_ratio: "15-minute movement vs. usual",
  H1_atr_ratio: "hourly movement vs. usual",
  atr_M5_H1: "short vs. long-term movement",
  atr_M15_H1: "15-minute vs. hourly movement",
  atr_H1_pct: "hourly movement, % of price",
  is_holiday: "US holiday",
  M5_rsi14: "5-minute RSI",
  M15_rsi14: "15-minute RSI",
  H1_rsi14: "hourly RSI",
  H4_rsi14: "4-hour RSI",
  D1_rsi14: "daily RSI",
  ret15_atr: "move in the last 15 minutes",
  ret60_atr: "move in the last 60 minutes",
  twap_z: "distance from the average price",
  sr_above_dist: "distance to nearest resistance",
  sr_below_dist: "distance to nearest support",
  sr_room_ratio: "room above vs. below",
  lvl_pdc_dist: "distance to yesterday's close",
  lvl_pdh_dist: "distance to yesterday's high",
  lvl_pdl_dist: "distance to yesterday's low",
  lvl_onh_dist: "distance to the overnight high",
  lvl_onl_dist: "distance to the overnight low",
  lvl_orbh_dist: "distance to the opening range high",
  lvl_orbl_dist: "distance to the opening range low",
  mac_vix: "VIX level",
  mac_vix_chg1: "VIX change, 1 day",
  mac_vix_chg5: "VIX change, 5 days",
  mac_vix9d_vix: "9-day vs. 30-day VIX",
  mac_vix_vix3m: "30-day vs. 3-month VIX",
  cash_gap_atr: "opening gap",
  min_to_EARN: "time to big company earnings",
  min_to_CPI: "time to US inflation data",
  min_to_FOMC: "time to the Fed decision",
  min_to_NFP: "time to the US jobs report",
  H1_ema200_slope: "slope of the 200-hour average",
  H1_ema200_dist: "distance to the 200-hour average",
  sess_range_adr: "today's range vs. a usual day",
  dow: "day of the week",
};

const SideCard = memo(function SideCard({ side, s }: { side: "long" | "short"; s: NomSide }) {
  const { L } = useNeuralLocale();
  const pct = usePct();
  const rows = [
    { v: s.p_tp_once, bar: "bg-up", text: L("Önce hedefe varır", "Reaches the target first") },
    { v: s.p_sl_once, bar: "bg-down", text: L("Önce stopa takılır", "Hits the stop first") },
    { v: s.p_zaman_asimi, bar: "bg-ink-4", text: L("Süre dolar, ikisi de olmaz", "Time runs out first") },
  ];
  const b = s.p_tp_bandi;
  return (
    <Panel title={side === "long" ? L("Yukarı planı", "The upward plan") : L("Aşağı planı", "The downward plan")}>
      <div className="p-6 pt-4">
        <ul className="space-y-4">
          {rows.map((r) => (
            <li key={r.bar}>
              <p className="mb-1.5 flex items-baseline justify-between gap-3 text-[17px]"><span>{r.text}</span><span className="font-display text-[24px] font-bold">{pct(r.v)}</span></p>
              <div className="h-3 overflow-hidden rounded-full bg-well"><div className={`h-full rounded-full ${r.bar}`} style={{ width: `${Math.max(0, r.v) * 100}%` }} /></div>
            </li>
          ))}
        </ul>
        <div className="mt-5 space-y-1.5 text-[15px] leading-6 text-ink-2">
          {b && <p>{L(`Model geçmişte buna yakın bir sayı verdiğinde hedefe ${pct(b.obs)} varıldı`, `When the model gave a similar number before, the target was reached ${pct(b.obs)} of the time`)} ({L("olası aralık", "likely range")} {pct(b.ci_lo)}–{pct(b.ci_hi)}).</p>}
          <p>{s.beklenen_r > 0
            ? L("Alış satış farkı düşülünce ortalama küçük bir artı bekleniyor.", "After costs, the average outcome is slightly positive.")
            : L("Alış satış farkı düşülünce ortalama sonuç ekside.", "After costs, the average outcome is negative.")}</p>
          {!s.kanitli && <p className="text-warn">{L("Bu hedefin işe yaradığını kanıtlayamadık; yalnız bilgi için.", "We haven't been able to show this target works; for information only.")}</p>}
        </div>
        <details className="mt-3 text-[15px]">
          <summary className="flex min-h-[44px] cursor-pointer items-center font-semibold text-brand">{L("En çok etkileyen 5 şey", "The 5 biggest influences")}</summary>
          <ul className="space-y-2 text-ink-2">
            {s.neden.map((r) => <li key={r.ozellik}><span className="text-ink">{L(r.ad, FEATURE_EN[r.ozellik] ?? r.ad)}</span>: {r.katki > 0 ? L("hedefi daha olası yapıyor", "makes the target more likely") : L("hedefi daha az olası yapıyor", "makes the target less likely")}</li>)}
          </ul>
        </details>
      </div>
    </Panel>
  );
});

/** Yakındaki fiyat seviyeleri, yukarıdan aşağıya sıralı. */
const Levels = memo(function Levels({ c }: { c: NomContext }) {
  const { L } = useNeuralLocale();
  const near = [...c.direncler.map((l) => ({ ...l, up: true })), ...c.destekler.map((l) => ({ ...l, up: false }))]
    .filter((l) => Math.abs(l.dist_atr) <= LADDER_SPAN_ATR).sort((a, b) => b.price - a.price);
  const row = (l: (typeof near)[number]) => (
    <li key={`${l.up}${l.price}`} className="flex items-baseline justify-between gap-4 py-2.5">
      <span className="text-[17px] font-semibold tabular-nums">{formatQuote(l.price)}</span>
      <span className="text-right text-[15px] text-ink-2">
        <span className={l.up ? "text-down" : "text-up"}>{L(`${formatNumber(Math.abs(l.price - c.fiyat), 0)} puan ${l.up ? "yukarıda" : "aşağıda"}`, `${formatNumber(Math.abs(l.price - c.fiyat), 0)} points ${l.up ? "above" : "below"}`)}</span>
        {L(`, ${l.tests} kez dönmüş`, `, turned here ${l.tests}×`)}
      </span>
    </li>
  );
  return (
    <Panel title={L("Yakındaki dönüş noktaları", "Nearby turning points")} note={L("Fiyatın daha önce durduğu ya da döndüğü yerler.", "Places where the price stopped or turned before.")}>
      <ul className="px-6 pb-6 pt-2">
        {near.filter((l) => l.up).map(row)}
        <li className="my-1 flex items-baseline justify-between rounded-2xl bg-raised px-4 py-3 -mx-4"><span className="text-[17px] font-bold tabular-nums">{formatQuote(c.fiyat)}</span><span className="text-[15px]">{L("fiyat şu an burada", "the price is here now")}</span></li>
        {near.filter((l) => !l.up).map(row)}
      </ul>
    </Panel>
  );
});

const RSI_ZONE: Record<string, [string, string]> = { "nötr": ["dengeli", "balanced"], "aşırı alım": ["çok yükselmiş", "stretched up"], "aşırı satım": ["çok düşmüş", "stretched down"] };

const REGIME: Record<string, [string, string]> = { trend: ["tek yöne gidiyor", "trending"], yatay: ["yatay", "sideways"] };
const COMPANY: Record<string, string> = { AAPL: "Apple", MSFT: "Microsoft", NVDA: "Nvidia", AMZN: "Amazon", GOOGL: "Alphabet", GOOG: "Alphabet", META: "Meta", TSLA: "Tesla", AVGO: "Broadcom", NFLX: "Netflix" };
const EVENT: Record<string, [string, string]> = { CPI: ["ABD enflasyonu", "US inflation"], NFP: ["ABD istihdamı", "US jobs report"], FOMC: ["Fed kararı", "Fed decision"] };

/** "EARN_TSLA" gibi kodları okunur ada çevirir. */
function eventName(code: string, tr: boolean): string {
  const ticker = /^EARN_(\w+)$/.exec(code)?.[1];
  if (ticker) return `${COMPANY[ticker] ?? ticker} ${tr ? "bilançosu" : "earnings"}`;
  return EVENT[code]?.[tr ? 0 : 1] ?? code;
}

/** İki günden uzaktaki olay saatle değil günle söylenir. */
function untilText(minutes: number, tr: boolean): string {
  const hours = Math.round(minutes / 60);
  if (hours >= 48) return tr ? `${Math.round(hours / 24)} gün sonra` : `in ${Math.round(hours / 24)} days`;
  return tr ? `${hours} saat sonra` : `in ${hours} ${hours === 1 ? "hour" : "hours"}`;
}

const Context = memo(function Context({ c }: { c: NomContext }) {
  const { L, locale } = useNeuralLocale();
  const tr = locale === "tr";
  return (
    <Panel title={L("Piyasanın hâli", "The market's mood")} note={L("RSI, fiyatın son dönemde ne kadar hızlı yükselip düştüğünü 0–100 arasında gösterir.", "RSI shows how fast the price has been rising or falling, from 0 to 100.")}>
      <div className="px-6 pb-6 pt-3">
        <ul className="space-y-3">
          {Object.entries(c.rsi).map(([tf, r]) => (
            <li key={tf} className="grid grid-cols-[76px_1fr_auto] items-center gap-3 text-[15px]">
              <span className="text-ink-2">{TF[tf] ? L(...TF[tf]) : tf}</span>
              <span className="relative h-2.5 rounded-full bg-well" aria-hidden>
                <span className="absolute inset-y-0 left-[30%] right-[30%] bg-raised" />
                <span className="absolute -top-[3px] h-4 w-4 -translate-x-1/2 rounded-full bg-brand" style={{ left: `${r.rsi14}%` }} />
              </span>
              <span className="w-36 text-right">{formatNumber(r.rsi14, 0)}, {RSI_ZONE[r.bolge] ? L(...RSI_ZONE[r.bolge]) : r.bolge}</span>
            </li>
          ))}
        </ul>
        <dl className="mt-5 space-y-2 border-t border-line/[0.08] pt-4 text-[15px]">
          <div className="flex justify-between gap-4"><dt className="text-ink-2">{L("Gidişat", "Pattern")}</dt><dd>{REGIME[c.rejim] ? L(...REGIME[c.rejim]) : c.rejim}</dd></div>
          <div className="flex justify-between gap-4"><dt className="text-ink-2">{L("Hareket, her zamankine göre", "Movement vs. usual")}</dt><dd>{c.atr_rejim_h1 == null ? "—" : `${formatNumber(c.atr_rejim_h1, 1)}×`}</dd></div>
          <div className="flex justify-between gap-4"><dt className="text-ink-2">{L("Tedirginlik (VIX)", "Nerves (VIX)")}</dt><dd>{c.vix ? `${formatNumber(c.vix.deger, 2)}, ${c.vix.rejim.startsWith("yüksek") ? L("yüksek", "high") : L("düşük", "low")}` : "—"}</dd></div>
          <div className="flex justify-between gap-4"><dt className="text-ink-2">{L("Yaklaşan olay", "Coming up")}</dt><dd>{c.yaklasan_olay ? `${eventName(c.yaklasan_olay.olay, tr)}, ${untilText(c.yaklasan_olay.dakika, tr)}` : "—"}</dd></div>
        </dl>
      </div>
    </Panel>
  );
});

function ReliabilityChart({ side, s }: { side: string; s: NomCalSide }) {
  const { L } = useNeuralLocale();
  const pct = usePct();
  const W = 260, H = 210, pad = 34;
  const ref = s.wf_referans ?? [];
  const maxP = Math.max(0.05, ...ref.map((r) => Math.max(r.hi, r.ci_hi)), ...(s.kovalar ?? []).map((k) => k.gerceklesen));
  const sx = (v: number) => pad + (v / maxP) * (W - pad - 8);
  const sy = (v: number) => H - pad - (v / maxP) * (H - pad - 8);
  return (
    <figure>
      <figcaption className="mb-2 text-[17px] font-semibold text-ink">{side}</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full max-w-sm" role="img" aria-label={L(`${side}: modelin söylediği ile gerçekte olan`, `${side}: what the model said and what happened`)}>
        <line x1={sx(0)} y1={sy(0)} x2={sx(maxP)} y2={sy(maxP)} stroke="rgb(var(--fx-line) / 0.35)" strokeDasharray="3 4" />
        {ref.map((r, i) => <line key={i} x1={sx(r.pred)} x2={sx(r.pred)} y1={sy(r.ci_lo)} y2={sy(r.ci_hi)} stroke="rgb(var(--fx-line) / 0.35)" strokeWidth="6" strokeLinecap="round" />)}
        {(s.kovalar ?? []).map((k, i) => <circle key={i} cx={sx(k.beklenen)} cy={sy(k.gerceklesen)} r={Math.min(3 + Math.sqrt(k.n) / 3, 8)} fill={k.bant_icinde ? "rgb(var(--fx-info))" : "rgb(var(--fx-warn))"} />)}
        <text x={W - 8} y={H - 10} textAnchor="end" className="fill-ink-2" fontSize="12">{L("modelin söylediği", "what the model said")} ({pct(maxP, 0)})</text>
        <text x="4" y="14" className="fill-ink-2" fontSize="12">{L("gerçekte olan", "what happened")}</text>
      </svg>
      <p className="text-[15px] leading-6 text-ink-2">
        {L(`${formatNumber(s.n, 0)} canlı deneme.`, `${formatNumber(s.n, 0)} live tests.`)}{" "}
        {s.mezuniyet && (s.mezuniyet.mezun ? L("Sınavı geçti.", "It passed the test.") : L(`Henüz sınavı geçmedi: ${s.mezuniyet.gun} gün, ${s.mezuniyet.bagimsiz_n} bağımsız örnek.`, `Hasn't passed the test yet: ${s.mezuniyet.gun} days, ${s.mezuniyet.bagimsiz_n} independent samples.`))}
        {s.drift_uyarisi && <span className="text-warn"> {L("Son dönemde isabeti kayıyor.", "Its accuracy has been slipping lately.")}</span>}
      </p>
    </figure>
  );
}

function Calibration({ h, g }: { h: NomHorizon; g: string }) {
  const { L } = useNeuralLocale();
  const q = useNomCalibration(h, g);
  return (
    <Details title={L("Model ne kadar tutarlı?", "How consistent is the model?")}>
      {q.isLoading && <LoadingRows rows={2} />}
      {q.error && <p className="text-[16px] text-ink-2">{L("Karneyi şu an alamadık.", "We couldn't load the track record.")}</p>}
      {q.data && q.data.n_satir === 0 && <p className="text-[16px] text-ink-2">{L("Bu ayar için henüz sonuçlanmış canlı deneme yok.", "No finished live tests for this setting yet.")}</p>}
      {q.data && q.data.n_satir > 0 && (
        <>
          <p className="mb-5 max-w-3xl text-[16px] leading-7 text-ink-2">{L("Her nokta canlı denemelerden bir grup. Kesik çizginin üstündeyse söylediği kadar olmuş demek. Açık çubuklar geçmiş testte görülen aralık; sarı noktalar o aralığın dışında kalanlar.", "Each dot is a group of live tests. On the dashed line means things happened as often as the model said. Pale bars show the range from past testing; yellow dots fell outside it.")}</p>
          <div className="grid gap-8 sm:grid-cols-2"><ReliabilityChart side={L("Yukarı planı", "The upward plan")} s={q.data.long} /><ReliabilityChart side={L("Aşağı planı", "The downward plan")} s={q.data.short} /></div>
        </>
      )}
    </Details>
  );
}

export default function ProbabilityEnginePanel({ asof }: { asof?: string | null }) {
  const { L, locale } = useNeuralLocale();
  const [h, setH] = useState<NomHorizon>("1h");
  const [g, setG] = useState("1.5x1.0");
  const q = useNomProbability(h, g, asof);
  const d = q.data;
  const atr = d?.atr_ufuk?.deger;
  const date = (iso: string) => new Date(iso).toLocaleString(locale === "tr" ? "tr-TR" : "en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
  const geometry = (key: string) => {
    const [tp, sl] = key.split("x").map(Number);
    return atr
      ? L(`Hedef ${formatNumber(tp * atr, 0)}, stop ${formatNumber(sl * atr, 0)} puan uzakta`, `Target ${formatNumber(tp * atr, 0)}, stop ${formatNumber(sl * atr, 0)} points away`)
      : L(`Hedef ${formatNumber(tp, 1)}, stop ${formatNumber(sl, 1)} mum boyu uzakta`, `Target ${formatNumber(tp, 1)}, stop ${formatNumber(sl, 1)} candle sizes away`);
  };
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <Pills<NomHorizon> label={L("Ne kadar sürede?", "Over how long?")} value={h} onChange={setH} options={NOM_HORIZONS.map((x) => ({ value: x.key, label: L(...HORIZON[x.key]) }))} />
        <select value={g} onChange={(e) => setG(e.target.value)} aria-label={L("Hedef ve stop ne kadar uzakta?", "How far are the target and stop?")} className={`${FIELD} !w-auto max-w-full`}>
          {NOM_GEOMETRIES.map((x) => <option key={x} value={x}>{geometry(x)}</option>)}
        </select>
      </div>
      {d?.yeniden_oynatma && <p className="text-[16px] text-warn">{L(`Geçmişten bir an: ${date(d.yeniden_oynatma)}`, `A moment from the past: ${date(d.yeniden_oynatma)}`)}</p>}

      {q.isLoading && <LoadingRows rows={4} />}
      {q.error && <StateMessage mood="worried">{L("Olasılıkları şu an alamadık. Birazdan yeniden deneyeceğiz.", "We couldn't load the odds. We'll try again shortly.")}</StateMessage>}
      {d && !d.tahmin && (
        <StateMessage>
          {L("Fiyat verisi taze değil, o yüzden sayı vermiyoruz.", "The price data isn't fresh, so we're not giving numbers.")} {d.aciklama} {d.veri && L(`Son fiyat ${date(d.veri.son_bar_kapanis_utc)}.`, `Last price ${date(d.veri.son_bar_kapanis_utc)}.`)}
        </StateMessage>
      )}
      {d?.tahmin && d.baglam && (
        <>
          <div>
            <h2 className="font-display !text-[26px] !font-bold md:!text-[32px]">{headline(d.durum, L)}</h2>
            <p className="mt-2 max-w-3xl text-[17px] leading-7 text-ink-2">
              {L("İki plan arasındaki fark yön sinyali değildir. Bunu 8.680 kez denedik: yön isabeti yazı turadan farksız çıktı. Sayıları “fiyat ne kadar gezer?” diye oku.", "The gap between the two plans is not a direction signal. We tested it 8,680 times and it was no better than a coin flip. Read the numbers as “how far might the price roam?”")}
            </p>
          </div>
          <div className="grid items-start gap-6 lg:grid-cols-2"><SideCard side="long" s={d.tahmin.long} /><SideCard side="short" s={d.tahmin.short} /></div>
          <div className="grid items-start gap-6 lg:grid-cols-2"><Levels c={d.baglam} /><Context c={d.baglam} /></div>
        </>
      )}
      <Calibration h={h} g={g} />
      {d && (
        <p className="text-[14px] leading-6 text-ink-2">
          Model {d.model.surum}{d.model.egitim_sonu && L(`, ${d.model.egitim_sonu} tarihine kadar öğrendi`, `, trained up to ${d.model.egitim_sonu}`)}
          {d.veri && L(`. Veri ${Math.round(d.veri.gecikme_sn)} saniye önceki`, `. Data is ${Math.round(d.veri.gecikme_sn)} seconds old`)}. {L("Karar vermene yardım eder, işlem açmaz.", "It helps you decide; it doesn't place trades.")}
        </p>
      )}
    </div>
  );
}
