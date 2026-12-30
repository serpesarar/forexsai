"use client";

/**
 * Görüş sayfası: önce cevap (altı model ne diyor), sonra nedenleri.
 *
 * Bütün değerler lib/api/neural.ts üzerinden gelir: fiyat ve mumlar MT5
 * kaydedicisinden, oylar ve kararlar motorlardan. Örnek değer yoktur;
 * ulaşılamayan kaynak "veri yok" diye görünür.
 */

import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Change } from "@/components/ui/Change";
import Opinions from "@/components/neural/Opinions";
import DebateLayer from "@/components/neural/DebateLayer";
import ModelDetailModal, { type DetailKey } from "@/components/neural/ModelDetailModal";
import SignalHistoryChart from "@/components/neural/SignalHistoryChart";
import PatternsPanel, { mapLivePatterns } from "@/components/neural/PatternsPanel";
import BreakoutRadarPanel from "@/components/neural/BreakoutRadarPanel";
import ShadowAccuracyCard from "@/components/neural/ShadowAccuracyCard";
import RangeBandRow from "@/components/neural/RangeBandRow";
import { useHydrateLocale, useNeuralLocale } from "@/components/neural/i18n";
import { buildIndicators, buildLog, buildSessions, buildVotes, macroComment, regimeView, vixComment, whenLabel } from "@/components/neural/liveView";
import { formatNumber } from "@/lib/market/format";
import { marketName, SIGNAL_PAGES } from "@/lib/market/names";
import { useNeuralLive } from "@/lib/api/neural";
import { atr } from "@/lib/market/indicators";
import {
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

/** 1 lot için $/puan. MT5 işlem geçmişinden ölçüldü (2026-12-22, bot_trades medyanı). */
const USD_PER_POINT: Record<string, number> = { "NDX.INDX": 1, "GDAXI.INDX": 1.12, XAUUSD: 100, "USOIL.FOREX": 100 };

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

// ─────────────────────────────────────────────────────────────────────────
// Page
// ─────────────────────────────────────────────────────────────────────────

export default function NeuralSymbolPage() {
  useHydrateLocale();
  const { L, locale } = useNeuralLocale();
  const params = useParams<{ symbol: string }>();
  const slug = (params?.symbol ?? "ndx").toLowerCase();
  const tr = locale === "tr";
  const page = SIGNAL_PAGES.find((x) => x.slug === slug) ?? SIGNAL_PAGES[0];
  const meta = { code: page.symbol, usdPerPoint: USD_PER_POINT[page.symbol] };
  const name = marketName(page.symbol, tr);
  const now = useNow();

  const live = useNeuralLive(meta.code);
  const [detail, setDetail] = useState<DetailKey | null>(null);
  const closeDetail = useCallback(() => setDetail(null), []);

  const regime = regimeView(live.regime?.raw, L);
  const votes = buildVotes(live, L);
  // Çekirdek verdikti = backend meta motoru (/api/meta/analyze); gölge izleyicinin
  // `meta` kaynağıyla sızıntısız ölçtüğü motorun ta kendisi. İstemcide ensemble
  // uydurulmaz: canlı verdikt yoksa ortak görüş çıkmadığı yazılır.
  const verdict = live.core ? { dir: live.core.dir as Dir, confidence: live.core.conf } : null;
  const indicators = buildIndicators(live, L);
  const agenda = now ? buildSessions(live.calendar, now, locale === "tr", L) : null;
  const log = now ? buildLog(live, now, L) : [];
  const timeline = now
    ? (live.decisions ?? []).slice(-TIMELINE_POINTS).map((d) => ({ t: whenLabel(d.ts, now), dir: d.dir as Dir, conf: d.conf }))
    : [];

  const active = live.active && live.active.entry && live.active.sl ? live.active : null;
  const atrValue = atr(live.hourly ?? []);
  const slPoints = active ? Math.abs(active.entry - active.sl) : atrValue ? atrValue * DEFAULT_STOP_ATR : null;

  // live chart patterns → DetectedPattern list for PatternsPanel
  const patterns = useMemo(
    () => (live.patterns?.length && live.patternCandles?.length ? mapLivePatterns(live.patterns, live.patternCandles, live.price?.value) : []),
    [live.patterns, live.patternCandles, live.price?.value],
  );

  const liveCount = live.sourcesOk;

  const feedAge = live.feed && now ? whenLabel(live.feed.lastBarTs, now) : null;

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <main className="mx-auto max-w-[1280px] space-y-5 px-4 pb-16 pt-5 md:px-8 md:pt-8">
        <nav aria-label={L("Piyasa seç", "Choose a market")} className="-mx-4 flex gap-2 overflow-x-auto px-4 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
          {SIGNAL_PAGES.map((x) => (
            <Link
              key={x.slug}
              href={`/neural/${x.slug}`}
              aria-current={x === page ? "page" : undefined}
              className={`flex h-11 shrink-0 items-center rounded-full px-5 text-[15px] ${x === page ? "bg-ink font-semibold text-canvas" : "bg-panel font-medium hover:bg-raised"}`}
            >
              {marketName(x.symbol, tr)}
            </Link>
          ))}
        </nav>

        <p className="flex flex-wrap items-baseline gap-x-3 gap-y-1 pt-2">
          <span className="text-2xl font-semibold tabular-nums">{live.price ? live.price.text : "—"}</span>
          {live.price && live.price.changePct !== null && <Change value={live.price.changePct} className="text-lg" />}
          <span className="text-sm text-ink-2">
            {live.loading
              ? L("Fiyat geliyor", "Getting the price")
              : feedAge
                ? live.feed?.stale
                  ? L(`Son fiyat ${feedAge}. Piyasa kapalı olabilir.`, `Last price at ${feedAge}. The market may be closed.`)
                  : L(`Son fiyat ${feedAge}`, `Last price at ${feedAge}`)
                : L("Fiyata ulaşamadık", "We couldn't get the price")}
          </span>
        </p>

        <Opinions votes={votes} verdict={verdict} loading={live.loading} onSelect={(id) => setDetail(id as DetailKey)} />

        <div className="grid gap-5 lg:grid-cols-2">
          <NeuralCard title={L("Piyasanın havası", "The mood of the market")}>
            {regime ? (
              <p className="text-lg leading-relaxed">{regime.comment}</p>
            ) : (
              <NoData loading={live.loading} />
            )}
            {live.debate && <DebateLayer onOpen={() => setDetail("debate")} live={live.debate} />}
          </NeuralCard>
          <NeuralCard title={L("Bu görüşler ne kadar tuttu?", "How often were these views right?")}>
            <ShadowAccuracyCard symbol={meta.code} sources={["meta"]} />
          </NeuralCard>
        </div>

        <NeuralCard title={L("Son ortak görüşler", "Recent combined views")}>
          {timeline.length ? <DecisionTimeline points={timeline} /> : <NoData loading={live.loading}>{L("Henüz kayda geçmiş bir görüş yok.", "No views have been recorded yet.")}</NoData>}
        </NeuralCard>

        <NeuralCard title={L("Sistem ne zaman ne dedi?", "What did the system say, and when?")}>
          {live.candles?.length ? (
            <SignalHistoryChart
              candles={live.candles}
              segments={live.segments ?? [{ from: 0, to: live.candles.length - 1, dir: "UNKNOWN" }]}
              active={active}
            />
          ) : (
            <NoData loading={live.loading} />
          )}
        </NeuralCard>

        <div className="grid items-start gap-5 lg:grid-cols-2">
          <div className="space-y-5">
          <NeuralCard title={L("Fiyat bir seviyeyi kırar mı?", "Could price break a level?")}>
            <BreakoutRadarPanel symbol={meta.code} />
          </NeuralCard>
          <NeuralCard title={L("Ne kadarlık işlem riskine uyar?", "What trade size fits your risk?")}>
            <RangeBandRow symbol={meta.code} active={live.active ?? null} />
            {slPoints ? (
              <PositionCalc
                slPoints={Number(slPoints.toFixed(slPoints >= 20 ? 0 : 2))}
                usdPerPoint={meta.usdPerPoint}
                symbolNote={`${active
                  ? L("Stop uzaklığı açık sinyalden geliyor.", "The stop distance comes from the open signal.")
                  : L(`Açık sinyal yok; stop uzaklığı saatlik olağan hareketin ${formatNumber(DEFAULT_STOP_ATR, 1)} katı alındı.`, `There's no open signal, so the stop distance is ${DEFAULT_STOP_ATR} times the usual hourly move.`)} ${L(`1 lotta her puan ${formatNumber(meta.usdPerPoint, 2, 0)} dolar (MT5 işlem geçmişinden ölçüldü). Bu bir hesaplama aracı, tavsiye değil.`, `Each point on 1 lot is $${meta.usdPerPoint} (measured from MT5 trade history). This is a calculator, not advice.`)}`}
              />
            ) : (
              <NoData loading={live.loading} />
            )}
          </NeuralCard>
          </div>
          <div className="space-y-5">
            <NeuralCard title={L("Fiyat nasıl hareket ediyor?", "How is price moving?")}>
              {indicators.length ? <IndicatorList items={indicators} /> : <NoData loading={live.loading} />}
            </NeuralCard>
          <NeuralCard title={L("Grafikte oluşan şekiller", "Shapes on the chart")}>
            <PatternsPanel patterns={patterns} scanned={live.patterns !== undefined} loading={live.loading} symbol={meta.code} />
          </NeuralCard>
          </div>
        </div>

        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          <NeuralCard title={L("Korku endeksi (VIX)", "Fear index (VIX)")}>
            {live.vix ? (
              <VixGauge
                value={live.vix.value}
                change={live.vix.asOf && now ? whenLabel(live.vix.asOf, now) : ""}
                comment={vixComment(live.vix.value, L).text}
                tone={vixComment(live.vix.value, L).tone}
              />
            ) : (
              <NoData loading={live.loading} />
            )}
          </NeuralCard>
          <NeuralCard title={L("Dolar ve faizler", "The dollar and rates")}>
            {live.macroTiles?.length ? <MacroTiles items={live.macroTiles} comment={macroComment(live.macroTiles, L)} tone="neutral" /> : <NoData loading={live.loading} />}
          </NeuralCard>
          <NeuralCard title={L("Hangi borsa açık?", "Which exchanges are open?")} className="md:col-span-2 lg:col-span-1">
            {agenda ? <SessionStrip sessions={agenda.sessions} nextEvent={agenda.summary} gateWarning={agenda.warning} /> : <NoData loading />}
          </NeuralCard>
        </div>

        {(live.whale || live.oil) && (
          <div className={`grid gap-5 ${live.whale && live.oil ? "lg:grid-cols-2" : ""}`}>
            {live.whale && (
              <NeuralCard title={L("Büyük yatırımcılar ne yapıyor?", "What are large investors doing?")}>
                <WhaleCotPanel {...live.whale} />
              </NeuralCard>
            )}
            {live.oil && (
              <NeuralCard title={L("Tankerler ve fiziksel petrol", "Tankers and physical oil")}>
                <OilIntelPanel {...live.oil} />
              </NeuralCard>
            )}
          </div>
        )}

        <div className="grid items-start gap-5 lg:grid-cols-2">
          <NeuralCard title={L(`${name} haberleri`, `${name} news`)}>
            {live.news?.length ? <NewsList items={live.news} /> : <NoData loading={live.loading} />}
          </NeuralCard>
          <NeuralCard title={L("Son olanlar", "What just happened")}>
            {log.length ? <CoreLog lines={log} /> : <NoData loading={live.loading} />}
          </NeuralCard>
        </div>

        {!live.loading && (
          <p className="text-center text-sm text-ink-2">
            {live.sourcesOk > 0
              ? L(`${live.sourcesTotal} veri kaynağından ${live.sourcesOk} tanesi bağlı.`, `${live.sourcesOk} of ${live.sourcesTotal} data sources are connected.`)
              : L("Sunucuya ulaşamadık. Birazdan yeniden deneyeceğiz.", "We couldn't reach the server. We'll try again shortly.")}
          </p>
        )}
      </main>

      <ModelDetailModal open={detail} onClose={closeDetail} votes={votes} details={live.details} debate={live.debate} />
    </div>
  );
}
