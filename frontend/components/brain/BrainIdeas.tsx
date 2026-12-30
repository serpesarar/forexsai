"use client";

import { Figure, Figures, goodBad, More, num, signed, symbolName, Tag } from "@/components/ai-ops/shared";
import { StateMessage } from "@/components/ui/PageShell";
import type { HypothesisItem } from "@/lib/api/secondBrain";

function Idea({ h, passed }: { h: HypothesisItem; passed: boolean }) {
  return (
    <li className="rounded-3xl bg-panel px-6 py-5">
      <div className="mb-2 flex flex-wrap items-center gap-3">
        <h3 className="min-w-0 flex-1 basis-60 font-display !text-[19px] !font-bold [overflow-wrap:anywhere]">{h.title}</h3>
        <Tag tone={passed ? "bg-up/15 text-up" : "bg-down/15 text-down"}>{h.gates_total} sınavdan {h.gates_passed} geçti</Tag>
      </div>
      <p className="mb-4 text-[16px] leading-7 [overflow-wrap:anywhere]">{h.verdict_reason}</p>
      <Figures>
        <Figure label="Deneme" value={num(h.sample_n)} />
        <Figure label="Yeni veride (R)" value={signed(h.oos_avg_r, 2)} tone={goodBad(h.oos_avg_r)} />
        <Figure label="Kazanma oranı" value={h.oos_wr == null ? "—" : `%${num(h.oos_wr * 100, 1)}`} />
        <Figure label="Maliyet artınca (R)" value={signed(h.spread_stress_r, 2)} tone={goodBad(h.spread_stress_r)} />
      </Figures>
      <More title="Kural ve ayrıntı">
        <p className="text-[15px] leading-6 text-ink-2 [overflow-wrap:anywhere]">
          {symbolName(h.symbol)}: {h.rule_spec}. Eski veride {signed(h.is_avg_r, 2)}R, ilk yarıda {signed(h.h1_r, 2)}R, ikinci yarıda {signed(h.h2_r, 2)}R.
          {h.bootstrap_p_ev != null && ` Kazançta olma olasılığı %${num(h.bootstrap_p_ev * 100, 1)}.`}
        </p>
      </More>
    </li>
  );
}

export default function BrainIdeas({ passed, failed }: { passed: HypothesisItem[]; failed: HypothesisItem[] }) {
  if (!passed.length && !failed.length) return <StateMessage>Henüz denenmiş bir fikir yok. Geçmişle çalışınca burada görünür.</StateMessage>;
  return (
    <div className="space-y-10">
      {([["Sınavı geçenler", passed, true], ["Elenenler", failed, false]] as const).map(([title, list, ok]) => list.length > 0 && (
        <section key={title}>
          <h2 className="mb-4 font-display !text-[26px] !font-bold">{title}</h2>
          <ul className="space-y-3">{list.map((h) => <Idea key={h.id} h={h} passed={ok} />)}</ul>
        </section>
      ))}
    </div>
  );
}
