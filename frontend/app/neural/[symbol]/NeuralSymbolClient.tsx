"use client";

/**
 * NEURAL PANEL — sembol başına tek büyük komuta ekranı.
 * Core (elektronik beyin) + 6 model sinapsı + Tartışma Konseyi +
 * sinyal-dalga grafiği + formasyon penceresi. Çoklu dil (TR/EN).
 *
 * Bütün değerler lib/api/neural.ts üzerinden gelir: fiyat ve mumlar MT5
 * kaydedicisinden, oylar ve kararlar motorlardan. Örnek değer yoktur;
 * ulaşılamayan kaynak "veri yok" diye görünür.
 */

import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import {
  Activity,
  BrainCircuit,
  CalendarClock,
  Gauge,
  History,
  Layers,
  LineChart,
  Newspaper,
  Radio,
  Shapes,
  TrendingUp,
} from "lucide-react";

import ModelSynapses from "@/components/neural/ModelSynapses";
import NeuralNav from "@/components/neural/NeuralNav";
import DebateLayer from "@/components/neural/DebateLayer";
import ModelDetailModal, { type DetailKey } from "@/components/neural/ModelDetailModal";
import SignalHistoryChart from "@/components/neural/SignalHistoryChart";
import PatternsPanel, { mapLivePatterns } from "@/components/neural/PatternsPanel";
import BreakoutRadarPanel from "@/components/neural/BreakoutRadarPanel";
import ShadowAccuracyCard from "@/components/neural/ShadowAccuracyCard";
import RangeBandRow from "@/components/neural/RangeBandRow";
import { useHydrateLocale, useNeuralLocale } from "@/components/neural/i18n";
import { buildIndicators, buildLog, buildSessions, buildVotes, macroComment, regimeView, vixComment, whenLabel } from "@/components/neural/liveView";
import { useNeuralLive } from "@/lib/api/neural";
import { atr } from "@/lib/market/indicators";
import {
  Comment,
  CoreLog,
  DecisionTimeline,
  IndicatorList,
  MacroTiles,
  NeuralCard,
  NewsList,
  NoData,
  OilIntelPanel,
  PositionCalc,
  SessionStrip,
  VixGauge,
  WhaleCotPanel,
  type Dir,
} from "@/components/neural/panels";

/** `usdPerPoint`: 1 lot için $/puan. MT5 işlem geçmişinden ölçüldü (2026-12-22, bot_trades medyanı). */
const SYMBOLS: Record<string, { code: string; name: [string, string]; usdPerPoint: number }> = {
  ndx: { code: "NDX.INDX", name: ["NASDAQ 100", "NASDAQ 100"], usdPerPoint: 1 },
  dax: { code: "GDAXI.INDX", name: ["DAX 40", "DAX 40"], usdPerPoint: 1.12 },
  xauusd: { code: "XAUUSD", name: ["ALTIN / USD", "GOLD / USD"], usdPerPoint: 100 },
  usoil: { code: "USOIL.FOREX", name: ["WTI PETROL", "WTI CRUDE"], usdPerPoint: 100 },
};

/** Aktif sinyal yoksa stop mesafesi saatlik ATR'nin bu katı alınır. */
const DEFAULT_STOP_ATR = 1.5;
const TIMELINE_POINTS = 6;
const CLOCK_TICK_MS = 30_000;

/** Dakikada iki kez yenilenen saat. Sunucuda null döner; saat farkı hidrasyonu bozmasın. */
function useNow(): Date | null {
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => {
    setNow(new Date());
    const id = setInterval(() => setNow(new Date()), CLOCK_TICK_MS);
    return () => clearInterval(id);
  }, []);
  return now;
}

const REGIME_TONE = {
  pos: { box: "border-emerald-500/20 bg-emerald-500/[0.05]", text: "text-up" },
  neg: { box: "border-red-500/20 bg-red-500/[0.05]", text: "text-down" },
  neutral: { box: "border-white/[0.08] bg-panel", text: "text-ink-2" },
} as const;

// ─────────────────────────────────────────────────────────────────────────
// Page
// ─────────────────────────────────────────────────────────────────────────

export default function NeuralSymbolPage() {
  useHydrateLocale();
  const { L, locale } = useNeuralLocale();
  const params = useParams<{ symbol: string }>();
  const slug = (params?.symbol ?? "ndx").toLowerCase();
  const meta = SYMBOLS[slug] ?? SYMBOLS.ndx;
  const name = L(...meta.name);
  const now = useNow();

  const live = useNeuralLive(meta.code);
  const [detail, setDetail] = useState<DetailKey | null>(null);
  const closeDetail = useCallback(() => setDetail(null), []);

  const regime = regimeView(live.regime?.raw, L);
  const votes = buildVotes(live, L);
  const answered = votes.filter((v) => !v.missing).length;
  // Çekirdek verdikti = backend meta motoru (/api/meta/analyze); gölge izleyicinin
  // `meta` kaynağıyla sızıntısız ölçtüğü motorun ta kendisi. İstemcide ensemble
  // uydurulmaz: canlı verdikt yoksa HOLD gösterilir.
  const verdict = live.core ? { dir: live.core.dir as Dir, confidence: live.core.conf } : { dir: "HOLD" as Dir, confidence: 0 };
  const indicators = buildIndicators(live, L);
  const agenda = now ? buildSessions(live.calendar, now, locale === "tr", L) : null;
  const log = now ? buildLog(live, now, L) : [];
  const timeline = now
    ? (live.decisions ?? []).slice(-TIMELINE_POINTS).map((d) => ({ t: whenLabel(d.ts, now), dir: d.dir as Dir, conf: d.conf }))
    : [];
  /** "CANLI" rozeti yalnız MT5 beslemesi tazeyken yanar. */
  const feedFresh = Boolean(live.feed && !live.feed.stale);

  const active = live.active && live.active.entry && live.active.sl ? live.active : null;
  const atrValue = atr(live.hourly ?? []);
  const slPoints = active ? Math.abs(active.entry - active.sl) : atrValue ? atrValue * DEFAULT_STOP_ATR : null;

  // live chart patterns → DetectedPattern list for PatternsPanel
  const patterns = useMemo(
    () => (live.patterns?.length && live.patternCandles?.length ? mapLivePatterns(live.patterns, live.patternCandles, live.price?.value) : []),
    [live.patterns, live.patternCandles, live.price?.value],
  );

  const liveCount = live.sourcesOk;

  return (
    <div className="min-h-screen bg-canvas text-white font-sans">
      {/* ambient backdrop */}
      <div className="pointer-events-none fixed inset-0" aria-hidden>
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_60%_50%_at_50%_-10%,rgba(34,211,238,0.08),transparent)]" />
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_50%_40%_at_80%_110%,rgba(168,85,247,0.05),transparent)]" />
      </div>

      {/* ── Ana sekme çubuğu + sembol alt-başlığı ───────────────────── */}
      <NeuralNav />
      <header className="border-b border-white/[0.05] bg-canvas/70 backdrop-blur">
        <div className="mx-auto flex max-w-[1500px] flex-wrap items-center gap-x-5 gap-y-2 px-4 py-2.5 md:px-8">
          <div className="flex items-center gap-3">
            <BrainCircuit size={16} className="text-cyan-400" />
            <div>
              <div className="text-sm font-bold tracking-wide">{name}</div>
              <div className="font-mono text-[9px] tracking-[0.25em] text-gray-600">{meta.code} · NEURAL PANEL</div>
            </div>
          </div>

          <div className="flex items-baseline gap-2.5">
            {live.price ? (
              <>
                <motion.span key={live.price.text} initial={{ opacity: 0.4 }} animate={{ opacity: 1 }} className="font-mono text-xl font-bold text-white">
                  {live.price.text}
                </motion.span>
                {live.price.changePct !== null && (
                  <span className={`font-mono text-sm ${live.price.up ? "text-up" : "text-down"}`}>
                    {live.price.up ? "▲ +" : "▼ −"}{Math.abs(live.price.changePct).toFixed(2)}%
                  </span>
                )}
              </>
            ) : (
              <span className="font-mono text-xl text-ink-3">—</span>
            )}
          </div>

          {/* sistem nabzı + canlı kaynak sayacı */}
          <div className="ml-auto hidden md:flex items-center gap-4 rounded-full border border-white/[0.06] bg-white/[0.02] px-4 py-2">
            <span className="flex items-center gap-1.5">
              <motion.span
                className={`h-1.5 w-1.5 rounded-full ${liveCount > 0 ? "bg-emerald-400" : "bg-amber-400"}`}
                animate={{ opacity: [1, 0.35, 1] }}
                transition={{ repeat: Infinity, duration: 2.2 }}
              />
              <span className="font-mono text-[9px] tracking-[0.2em] text-gray-500">
                {live.loading
                  ? L("BAĞLANIYOR…", "CONNECTING…")
                  : `${L("CANLI KAYNAK", "LIVE SOURCES")} ${liveCount}/${live.sourcesTotal}`}
              </span>
            </span>
            <span className="flex items-center gap-1.5">
              <span className={`h-1.5 w-1.5 rounded-full ${feedFresh && live.feed?.fromMt5 ? "bg-emerald-400" : "bg-gray-700"}`} />
              <span className="font-mono text-[10px] text-ink-3">
                {live.feed && now
                  ? `${live.feed.fromMt5 ? "MT5" : live.feed.source} · ${L("son mum", "last candle")} ${whenLabel(live.feed.lastBarTs, now)}`
                  : `MT5 · ${L("veri yok", "no data")}`}
              </span>
            </span>
          </div>
        </div>
      </header>

      <main className="relative mx-auto max-w-[1500px] px-4 pb-16 md:px-8">
        {/* ── THE CORE ────────────────────────────────────────────────── */}
        <section className="pt-10 pb-6 md:pt-14">
          <div className="mb-8 text-center">
            <motion.p
              initial={{ opacity: 0, letterSpacing: "0.8em" }}
              animate={{ opacity: 1, letterSpacing: "0.45em" }}
              transition={{ duration: 1.2, ease: [0.22, 1, 0.36, 1] }}
              className="font-mono text-[10px] uppercase text-cyan-500/70"
            >
              {L("Yapay Zekâ Çekirdeği", "Artificial Intelligence Core")}
            </motion.p>
            <motion.h1
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.2, duration: 0.8 }}
              className="mt-2 text-2xl md:text-3xl font-light text-gray-300"
            >
              {live.loading ? L("Modeller sorgulanıyor, ", "Querying the models, the ") : L(answered === 6 ? "6 modelin tamamı yanıt verdi, " : `6 modelden ${answered} tanesi yanıt verdi, `, `${answered} of 6 models responded, the `)}
              <span className="font-bold text-white">Core</span>
              {live.loading ? L(" kararını bekliyor", " is waiting") : live.core ? L(" kararını verdi", " made the call") : L(" karar üretmedi", " made no call")}
            </motion.h1>
          </div>

          <ModelSynapses
            votes={votes}
            direction={verdict.dir}
            confidence={verdict.confidence}
            onSelect={(id) => setDetail(id as DetailKey)}
          />

          {/* regime banner */}
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.9, duration: 0.7 }}
            className={`mx-auto mt-8 max-w-3xl rounded-2xl border px-5 py-4 text-center ${REGIME_TONE[regime?.tone ?? "neutral"].box}`}
          >
            <div className={`mb-1 font-mono text-[10px] tracking-[0.3em] ${REGIME_TONE[regime?.tone ?? "neutral"].text}`}>
              {L("PİYASA REJİMİ", "MARKET REGIME")} · {regime?.label ?? "—"}
            </div>
            <p className="text-[13px] leading-relaxed text-ink-2">
              {regime?.comment ?? (live.loading ? L("Yükleniyor…", "Loading…") : L("Rejim motoru şu an yanıt vermiyor.", "The regime engine isn't responding right now."))}
            </p>
          </motion.div>

          {/* Core sinyallerinin sızıntısız canlı karnesi (shadow tracker: meta) */}
          <div className="mx-auto mt-6 max-w-3xl">
            <ShadowAccuracyCard symbol={meta.code} sources={["meta"]} />
          </div>

          {/* Tartışma Konseyi — CIO bias'ı Core'a akar */}
          {live.debate && (
            <div className="mt-10">
              <DebateLayer onOpen={() => setDetail("debate")} live={live.debate} />
            </div>
          )}
        </section>

        {/* ── Row 0: Bugünün karar akışı ─────────────────────────────── */}
        <NeuralCard title={L("Çekirdeğin Son Kararları", "The Core's Latest Decisions")} icon={<History size={14} />}>
          {timeline.length ? <DecisionTimeline points={timeline} /> : <NoData loading={live.loading}>{L("Kayda geçmiş karar bulunamadı.", "No recorded decisions found.")}</NoData>}
        </NeuralCard>

        {/* ── Row 1: VIX · Makro · Seans ─────────────────────────────── */}
        <div className="mt-5 grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
          <NeuralCard title={L("VIX — Korku Endeksi", "VIX — Fear Index")} icon={<Gauge size={14} />} live={Boolean(live.vix)}>
            {live.vix ? (
              <VixGauge
                value={live.vix.value}
                change={live.vix.asOf && now ? whenLabel(live.vix.asOf, now) : ""}
                comment={vixComment(live.vix.value, L).text}
                tone={vixComment(live.vix.value, L).tone}
              />
            ) : <NoData loading={live.loading} />}
          </NeuralCard>

          <NeuralCard title={L("Makro Ortam", "Macro Environment")} icon={<Activity size={14} />} delay={0.1}>
            {live.macroTiles?.length ? <MacroTiles items={live.macroTiles} comment={macroComment(live.macroTiles, L)} tone="neutral" /> : <NoData loading={live.loading} />}
          </NeuralCard>

          <NeuralCard title={L("Seanslar & Takvim", "Sessions & Calendar")} icon={<CalendarClock size={14} />} delay={0.2} className="md:col-span-2 xl:col-span-1">
            {agenda ? <SessionStrip sessions={agenda.sessions} nextEvent={agenda.summary} gateWarning={agenda.warning} /> : <NoData loading />}
          </NeuralCard>
        </div>

        {/* ── Row 2: Göstergeler · Seviyeler · Fakeout Radarı ────────── */}
        <div className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-2">
          <NeuralCard title={L("Göstergeler — Tek Bakışta", "Indicators — At a Glance")} icon={<TrendingUp size={14} />} live={feedFresh && indicators.length > 0}>
            {indicators.length ? <IndicatorList items={indicators} /> : <NoData loading={live.loading} />}
          </NeuralCard>

          <NeuralCard
            title={L("Kırılım Radarı — Destek/Direnç", "Breakout Radar — Support/Resistance")}
            icon={<Layers size={14} />}
            delay={0.1}
          >
            <BreakoutRadarPanel symbol={meta.code} />
          </NeuralCard>
        </div>

        {/* ── Row 3: SİNYAL GRAFİĞİ (yeni aktif sinyal paneli) ───────── */}
        <div className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-[2fr_1fr]">
          <NeuralCard title={L("Sinyal Haritası — Sistem Ne Zaman Ne Dedi?", "Signal Map — What Did The System Say, When?")} icon={<LineChart size={14} />} live={feedFresh}>
            {live.candles?.length ? (
              <SignalHistoryChart
                candles={live.candles}
                segments={live.segments ?? [{ from: 0, to: live.candles.length - 1, dir: "UNKNOWN" }]}
                active={active}
              />
            ) : <NoData loading={live.loading} />}
          </NeuralCard>

          <NeuralCard title={L("Risk & Pozisyon", "Risk & Position")} icon={<Shapes size={14} />} delay={0.1}>
            {live.active && (
              <div className="mb-4 flex items-center justify-between rounded-xl border border-white/[0.06] bg-white/[0.02] px-4 py-3">
                <span className={`font-mono text-xs font-bold tracking-[0.15em] ${live.active.dir === "BUY" ? "text-emerald-300" : "text-red-300"}`}>
                  {live.active.dir === "BUY" ? "▲ BUY" : "▼ SELL"} · %{live.active.conf}
                </span>
                <span className="font-mono text-[9px] tracking-[0.2em] text-gray-600 uppercase">{live.active.model}</span>
              </div>
            )}
            <RangeBandRow symbol={meta.code} active={live.active ?? null} />
            {slPoints ? (
              <PositionCalc
                slPoints={Number(slPoints.toFixed(slPoints >= 20 ? 0 : 2))}
                usdPerPoint={meta.usdPerPoint}
                symbolNote={`${active
                  ? L("Stop mesafesi aktif sinyalden.", "Stop distance comes from the active signal.")
                  : L(`Aktif sinyal yok; stop mesafesi ${DEFAULT_STOP_ATR} × saatlik ATR.`, `No active signal; stop distance is ${DEFAULT_STOP_ATR} × hourly ATR.`)} ${L(`1 lot = ${meta.usdPerPoint} $/puan (MT5 işlem geçmişinizden ölçüldü).`, `1 lot = $${meta.usdPerPoint}/point (measured from your MT5 trade history).`)}`}
              />
            ) : <NoData loading={live.loading} />}
          </NeuralCard>
        </div>

        {/* ── Row 4: Haberler · Formasyonlar ─────────────────────────── */}
        <div className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-2">
          <NeuralCard title={L(`${name} Haber Akışı`, `${name} News Feed`)} icon={<Newspaper size={14} />} live={Boolean(live.news?.length)}>
            {live.news?.length ? <NewsList items={live.news} /> : <NoData loading={live.loading} />}
            <Comment>
              {L("Sarı noktalar haberin bu sembolle ilgisini gösterir, yön söylemez.", "Amber dots show how relevant the headline is to this symbol, not direction.")}
            </Comment>
          </NeuralCard>

          <NeuralCard title={L("Tespit Edilen Formasyonlar", "Detected Patterns")} icon={<Shapes size={14} />} live={feedFresh && patterns.length > 0} delay={0.1}>
            <PatternsPanel patterns={patterns} scanned={live.patterns !== undefined} loading={live.loading} symbol={meta.code} />
          </NeuralCard>
        </div>

        {/* ── Row 4.5: Sembol-özel istihbarat ────────────────────────── */}
        {(live.whale || live.oil) && (
          <div className={`mt-5 grid grid-cols-1 gap-5 ${live.whale && live.oil ? "xl:grid-cols-2" : ""}`}>
            {live.whale && (
              <NeuralCard title={L("Kurumsal Konum — COT & Whale", "Institutional Positioning — COT & Whale")} icon={<Activity size={14} />}>
                <WhaleCotPanel
                  pressure={live.whale.pressure}
                  label={live.whale.label}
                  specLongPct={live.whale.specLongPct}
                  specNet={live.whale.specNet}
                  commNet={live.whale.commNet}
                />
              </NeuralCard>
            )}
            {live.oil && (
              <NeuralCard title={L("Tanker & Fiziksel Piyasa İstihbaratı", "Tanker & Physical Market Intelligence")} icon={<Radio size={14} />} delay={0.1}>
                <OilIntelPanel {...live.oil} />
              </NeuralCard>
            )}
          </div>
        )}

        {/* ── Row 5: Core günlüğü ────────────────────────────────────── */}
        <div className="mt-5">
          <NeuralCard title={L("Kayıtlar — Son Sinyaller ve Kararlar", "Log — Latest Signals and Decisions")} icon={<Radio size={14} />}>
            {log.length ? <CoreLog lines={log} /> : <NoData loading={live.loading} />}
          </NeuralCard>
        </div>

        {/* durum notu */}
        <p className="mt-10 text-center font-mono text-[10px] tracking-[0.25em] text-gray-700">
          {live.loading
            ? L("CANLI KAYNAKLARA BAĞLANIYOR…", "CONNECTING TO LIVE SOURCES…")
            : liveCount > 0
            ? L(`${live.sourcesTotal} KAYNAKTAN ${liveCount} TANESİ BAĞLI`, `${liveCount} OF ${live.sourcesTotal} SOURCES CONNECTED`)
            : L("SUNUCUYA ULAŞILAMIYOR", "THE SERVER IS UNREACHABLE")}
        </p>
      </main>

      {/* detay pencereleri */}
      <ModelDetailModal open={detail} onClose={closeDetail} votes={votes} details={live.details} debate={live.debate} />
    </div>
  );
}
