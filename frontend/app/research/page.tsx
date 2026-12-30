"use client";

import { useState } from "react";
import { useNeuralLocale } from "@/components/neural/i18n";
import { LoadingRows, PageShell, Panel, Pills, StateMessage } from "@/components/ui/PageShell";
import { useModelTrackRecord } from "@/lib/api/market";
import { wholePercent } from "@/lib/market/format";

const DAY_OPTIONS = [7, 30, 90];
/** Bundan az sonuçlanmış sinyalde oran tesadüfe çok açıktır. */
const MIN_SAMPLE = 30;

export default function ResearchPage() {
  const { L } = useNeuralLocale();
  const [days, setDays] = useState(30);
  const { data, isLoading } = useModelTrackRecord(days);
  const rows = [...(data ?? [])].sort((a, b) => b.with_outcome - a.with_outcome);

  return (
    <PageShell
      narrow
      title={L("Kim ne kadar tuttu?", "Who got it right?")}
      subtitle={L("Modellerin canlıda söyledikleri ve sonunda ne olduğu.", "What the models said live, and what actually happened.")}
      actions={<Pills<number> label={L("Dönem", "Period")} value={days} onChange={setDays} options={DAY_OPTIONS.map((d) => ({ value: d, label: L(`${d} gün`, `${d} days`) }))} />}
    >
      {isLoading ? <LoadingRows /> : !data ? <StateMessage mood="worried">{L("Karneyi şu an alamadık.", "We couldn't load the track record.")}</StateMessage>
        : rows.length === 0 ? <StateMessage>{L("Bu dönemde kayıtlı görüş yok.", "No opinions recorded in this period.")}</StateMessage> : (
        <>
          <ul className="space-y-3">
            {rows.map((m) => {
              const enough = m.with_outcome >= MIN_SAMPLE;
              const rate = m.target_hit_rate * 100;
              return (
                <li key={m.strategy} className="rounded-3xl bg-panel px-6 py-5">
                  <div className="flex items-baseline justify-between gap-4">
                    <h2 className="min-w-0 break-words !text-[18px] !font-semibold">{m.strategy}</h2>
                    <span className={`shrink-0 font-display text-[24px] font-bold ${enough ? "" : "text-ink-2"}`}>{m.with_outcome ? wholePercent(rate) : "—"}</span>
                  </div>
                  {m.with_outcome > 0 && <div className="my-2.5 h-2.5 overflow-hidden rounded-full bg-well" aria-hidden><div className={`h-full rounded-full ${enough ? "bg-info" : "bg-ink-4"}`} style={{ width: `${rate}%` }} /></div>}
                  <p className="text-[15px] leading-6 text-ink-2">
                    {m.with_outcome === 0 ? L(`${m.total_predictions} görüş verdi, hiçbiri henüz sonuçlanmadı.`, `${m.total_predictions} opinions, none settled yet.`)
                      : L(`${m.with_outcome} sonuçtan ${m.target_hits} hedefe vardı, ${m.stop_hits} stopa takıldı.`, `Of ${m.with_outcome} results, ${m.target_hits} reached the target and ${m.stop_hits} hit the stop.`)}
                    {m.expired > 0 && L(` ${m.expired} görüşün de süresi doldu.`, ` Another ${m.expired} ran out of time.`)}
                    {m.with_outcome > 0 && !enough && ` ${L("Sayı az, tesadüf olabilir.", "Too few to rule out luck.")}`}
                  </p>
                </li>
              );
            })}
          </ul>
          <p className="mt-5 text-[15px] leading-6 text-ink-2">
            {L("Yüzde, hedefe varanların payı. Tek başına kazandırır demek değil: hedef ve stop uzaklıkları modelden modele değişir.", "The percentage is the share that reached the target. It doesn't mean a model makes money: target and stop distances differ between models.")}
          </p>
        </>
      )}
    </PageShell>
  );
}
