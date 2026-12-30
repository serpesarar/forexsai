"use client";

/**
 * ShadowAccuracyCard — sızıntısız paper-trade doğrulama karnesi.
 *
 * Backend: GET /api/shadow-tracker/report?symbol=&days=
 * Kaynak başına (pattern | fakeout) canlı isabet istatistiği gösterir:
 * n, kazanç/kayıp, isabet %, ortalama R. n<10 iken "veri birikiyor" der —
 * küçük örneklemle isabet iddia etmez (dürüstlük ilkesi).
 *
 * Ölçüm sözleşmesi (shadow_trade_tracker): giriş = karar anındaki son
 * KAPANMIŞ 5m barın kapanışı; çözüm yalnız SONRAKİ barların high/low'u ile;
 * aynı barda TP+SL → konservatif LOSS. Geleceği görme / geriye bakma yok.
 */

import { useEffect, useState } from "react";
import { buildApiUrl } from "@/lib/api/base";
import { useNeuralLocale } from "@/components/neural/i18n";
import { formatNumber, wholePercent } from "@/lib/market/format";

interface Agg {
  total: number;
  open: number;
  wins: number;
  losses: number;
  expired: number;
  win_rate: number | null;
  avg_r: number | null;
  sample_warning: boolean;
}

interface ShadowReport {
  success: boolean;
  db_degraded?: boolean;
  overall?: Agg;
  by_source?: Record<string, Agg>;
  by_confidence?: Record<string, Agg>;
  recent?: {
    id: number | string;
    source: string;
    pattern: string;
    direction: string;
    confidence: number;
    status: string;
    r_multiple: number | null;
  }[];
}

const POLL_MS = 60_000;

function SourceRow({ label, agg }: { label: string; agg?: Agg }) {
  const { L } = useNeuralLocale();
  const resolved = agg ? agg.wins + agg.losses : 0;
  if (!agg || agg.win_rate === null || resolved === 0) {
    return (
      <p className="text-[15px] text-ink-2">
        {label}: {agg?.total ? L(`${agg.total} deneme sürüyor, henüz sonuçlanan yok.`, `${agg.total} trials are open, none has finished yet.`) : L("henüz denenmedi.", "not tested yet.")}
      </p>
    );
  }
  return (
    <div>
      <p className="flex items-baseline gap-3">
        <span className="font-display text-3xl font-bold">{wholePercent(agg.win_rate)}</span>
        <span className="text-[15px]">
          {L(`${label}: sonuçlanan ${resolved} denemenin ${agg.wins} tanesi tuttu`, `${label}: ${agg.wins} of ${resolved} finished trials were right`)}
        </span>
      </p>
      <div className="mt-3 h-2 overflow-hidden rounded-full bg-well" aria-hidden>
        <div className="h-full rounded-full bg-info" style={{ width: `${agg.win_rate}%` }} />
      </div>
      <p className="mt-2 text-sm text-ink-2">
        {agg.sample_warning && L("Deneme sayısı az; bu orana henüz güvenme. ", "There are few trials, so don't rely on this rate yet. ")}
        {agg.open > 0 && L(`${agg.open} deneme sürüyor. `, `${agg.open} trials are still open. `)}
        {agg.avg_r !== null && L(`Ortalama sonuç, alınan riskin ${formatNumber(agg.avg_r)} katı.`, `The average result is ${formatNumber(agg.avg_r)} times the risk taken.`)}
      </p>
    </div>
  );
}

export default function ShadowAccuracyCard({
  symbol,
  sources = ["fakeout", "pattern"],
}: {
  symbol?: string;
  sources?: ("fakeout" | "pattern" | "meta")[];
}) {
  const { L } = useNeuralLocale();
  const [report, setReport] = useState<ShadowReport | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const qs = symbol ? `?symbol=${encodeURIComponent(symbol)}&days=30` : "?days=30";
        const res = await fetch(buildApiUrl(`/api/shadow-tracker/report${qs}`));
        if (!res.ok) throw new Error(String(res.status));
        const json = (await res.json()) as ShadowReport;
        if (alive) {
          setReport(json.success ? json : null);
          setError(!json.success);
        }
      } catch {
        if (alive) setError(true);
      }
    };
    load();
    const id = setInterval(load, POLL_MS);
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, [symbol]);

  if (error) return null; // backend eski sürümse kartı hiç gösterme (sessiz)
  if (!report) {
    return <div className="h-16 animate-pulse rounded-2xl bg-raised" />;
  }

  const labels: Record<string, [string, string]> = {
    fakeout: ["Kırılım tahminleri", "Breakout calls"],
    pattern: ["Şekil tespitleri", "Shape detections"],
    meta: ["Ortak görüş", "Combined view"],
  };

  return (
    <div className="space-y-4">
      {sources.map((s) => (
        <SourceRow key={s} label={L(...labels[s])} agg={report.by_source?.[s]} />
      ))}
      <p className="text-sm leading-relaxed text-ink-2">
        {L("Son 30 gün. Her görüşte sanal bir işlem açılır ve yalnız sonrasında olan fiyatla ölçülür; gerçek para kullanılmaz.", "Last 30 days. Each view opens a paper trade, measured only on the prices that follow. No real money is used.")}
        {report.db_degraded && ` ${L("Kayıtların bir kısmına şu an ulaşılamıyor.", "Some records can't be reached right now.")}`}
      </p>
    </div>
  );
}
