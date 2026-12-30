"use client";

/**
 * 60 dk fiyat bandı satırı — "Risk & Pozisyon" kartı için.
 * Kaynak yöntem: day-trader-skill / trader-timemachine (MIT). DTS-03: %90 bant tüm TF/sembollerde kalibre (A).
 * Bant YÖN söylemez; aktif sinyalin TP1/SL'sinin banda göre konumunu gösterir (DTS-06: panel sinyallerinde
 * "TP1 %90 bandın dışında" zayıf olumsuz işaret — yalnız bilgi).
 */

import { useRangeBand } from "@/lib/api/timeMachine";
import { formatQuote } from "@/lib/market/format";
import { useNeuralLocale } from "./i18n";

interface ActiveSignal {
  dir: string;
  entry: number;
  tps: number[];
  sl: number;
}

export default function RangeBandRow({ symbol, active }: { symbol: string; active?: ActiveSignal | null }) {
  const { L } = useNeuralLocale();
  const { data, isLoading, error } = useRangeBand(symbol, "5m", 60);
  if (isLoading) return <div className="mb-5 h-16 animate-pulse rounded-2xl bg-raised" />;
  if (error || !data) return null;

  const long = active?.dir === "BUY";
  const entry = active?.entry || 0;
  const tp1 = active?.tps?.[0];
  const p5 = entry ? entry * data.rel_p5 : 0;
  const p95 = entry ? entry * data.rel_p95 : 0;
  const p25 = entry ? entry * data.rel_p25 : 0;
  const p75 = entry ? entry * data.rel_p75 : 0;
  const tpOutside = active && tp1 ? (long ? tp1 > p95 : tp1 < p5) : null;
  const slInside = active && active.sl ? active.sl >= p25 && active.sl <= p75 : null;

  return (
    <div className="mb-5 rounded-2xl bg-raised p-4">
      <p className="text-[15px] text-ink-2">{L("Önümüzdeki bir saatte büyük olasılıkla bu aralıkta kalır", "Over the next hour it will most likely stay between")}</p>
      <p className="mt-1 text-lg font-semibold tabular-nums">
        {formatQuote(data.p5)} – {formatQuote(data.p95)}
      </p>
      {active && tp1 ? (
        <p className="mt-2 text-[15px]">
          <span className={tpOutside ? "text-warn" : "text-up"}>
            {tpOutside ? L("Açık sinyalin hedefi bu aralığın dışında; bir saatte nadir görülür.", "The open signal's target is outside this range, which is rare within an hour.") : L("Açık sinyalin hedefi bu aralığın içinde.", "The open signal's target is inside this range.")}
          </span>{" "}
          {slInside && <span className="text-warn">{L("Stop seviyesi olağan dalgalanmaya yakın.", "The stop is within normal back-and-forth.")}</span>}
        </p>
      ) : null}
      <p className="mt-2 text-sm text-ink-2">{L("Son 60 işlem gününün aynı saatine bakar, 10 seferin 9'unu kapsar. Yön söylemez.", "Based on the same hour over the last 60 sessions; it covers 9 times out of 10. It doesn't tell direction.")}</p>
    </div>
  );
}
