"use client";

import { FileText } from "lucide-react";
import { useState } from "react";
import { useNeuralLocale } from "@/components/neural/i18n";
import { LoadingRows, PageShell, Panel, Pills, StateMessage, TH } from "@/components/ui/PageShell";
import { useModelTrackRecord } from "@/lib/api/market";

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
      icon={FileText}
      title={L("Model Karnesi", "Model Track Record")}
      subtitle={L("Modellerin canlıda kaydettiği sinyallerin gerçekleşen sonuçları.", "Actual outcomes of the signals the models recorded live.")}
      actions={<Pills<number> value={days} onChange={setDays} options={DAY_OPTIONS.map((d) => ({ value: d, label: L(`${d} gün`, `${d} days`) }))} />}
    >
      {isLoading ? <LoadingRows /> : !data ? <StateMessage mood="worried">{L("Karne şu an alınamıyor.", "The track record can't be loaded right now.")}</StateMessage>
        : rows.length === 0 ? <StateMessage>{L("Bu dönemde kayıtlı sinyal yok.", "No signals recorded in this period.")}</StateMessage> : (
        <>
          <Panel className="overflow-x-auto">
            <table className="w-full min-w-[620px] text-sm">
              <thead>
                <tr className="border-b border-white/[0.08]">
                  <th className={`${TH} text-left`}>Model</th>
                  <th className={`${TH} text-right`}>{L("Sinyal", "Signals")}</th>
                  <th className={`${TH} text-right`}>{L("Sonuçlanan", "Resolved")}</th>
                  <th className={`${TH} text-right`}>{L("Hedef", "Target")}</th>
                  <th className={`${TH} text-right`}>{L("Stop", "Stop")}</th>
                  <th className={`${TH} text-right`}>{L("Süresi dolan", "Expired")}</th>
                  <th className={`${TH} text-right`}>{L("Hedefe ulaşma", "Target rate")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06]">
                {rows.map((m) => (
                  <tr key={m.strategy}>
                    <td className="p-4 font-semibold">{m.strategy}</td>
                    <td className="p-4 text-right font-mono text-ink-2">{m.total_predictions}</td>
                    <td className="p-4 text-right font-mono text-ink-2">{m.with_outcome}</td>
                    <td className="p-4 text-right font-mono text-up">{m.target_hits}</td>
                    <td className="p-4 text-right font-mono text-down">{m.stop_hits}</td>
                    <td className="p-4 text-right font-mono text-ink-3">{m.expired}</td>
                    <td className={`p-4 text-right font-mono ${m.with_outcome < MIN_SAMPLE ? "text-ink-3" : "font-semibold"}`}>
                      {m.with_outcome ? `%${(m.target_hit_rate * 100).toFixed(1)}` : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
          <p className="mt-3 text-sm text-ink-3">
            {L(`Hedefe ulaşma oranı tek başına kârlılık göstermez; hedef ve stop mesafeleri farklıdır. ${MIN_SAMPLE} sonuçtan azı soluk yazılır.`, `The target rate alone doesn't show profitability; target and stop distances differ. Fewer than ${MIN_SAMPLE} outcomes are dimmed.`)}
          </p>
        </>
      )}
    </PageShell>
  );
}
