"use client";

/** Önerinin geçmiş işlemler üzerinde denenmiş hali. */
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "@/components/evolution/toast";
import { aiOps, type DiscriminatorAnalysis, type Proposal, type SimulatedMetric } from "@/lib/api/aiOps";
import { errorText, Figure, Figures, goodBad, More, num, signed, SMALL } from "./shared";

const VERDICT: Record<string, { text: string; tone: string }> = {
  unanimously_better: { text: "Geçmişte denendiğinde her ölçü iyileşti.", tone: "text-up" },
  unanimously_better_but_noisy_filter: { text: "Ölçüler iyileşti ama kazanan işlemleri de engelliyor.", tone: "text-warn" },
  noisy_filter: { text: "Kazanan işlemleri fazla engelliyor.", tone: "text-down" },
  unanimously_worse: { text: "Geçmişte denendiğinde hiçbir ölçü iyileşmedi.", tone: "text-down" },
  insignificant: { text: "Belirgin bir fark yaratmıyor.", tone: "text-ink" },
  insufficient_data: { text: "Karar vermek için yeterli veri yok.", tone: "text-ink" },
  mixed: { text: "Bazı ölçüler iyileşti, bazıları kötüleşti.", tone: "text-warn" },
};

const ROBUST: Record<string, string> = {
  robust: "Modelin hiç görmediği günlerde de işe yaradı.",
  marginally_overfit: "Görmediği günlerde etkisi biraz azaldı.",
  overfit: "Görmediği günlerde etkisi belirgin azaldı.",
  highly_overfit: "Görmediği günlerde işe yaramadı.",
  broken: "Gördüğü günlerde bile işe yaramadı.",
  insufficient_data: "Görmediği günler için yeterli veri yok.",
  insignificant_in_sample: "Etkisi ölçülemeyecek kadar küçük.",
};

function Deeper({ id }: { id: string }) {
  const [result, setResult] = useState<DiscriminatorAnalysis | null>(null);
  const run = useMutation({
    mutationFn: () => aiOps.discriminatorAnalysis(id, 60),
    onSuccess: (d) => setResult(d.result),
    onError: (e) => toast.error(`İnceleme yapılamadı: ${errorText(e)}`),
  });
  if (!result) {
    return (
      <div className="flex flex-wrap items-center gap-3">
        <p className="min-w-0 flex-1 basis-60 text-[15px] leading-6 text-ink-2">Kazananları kaybedenlerden ayıran bir işaret aranabilir.</p>
        <button type="button" className={SMALL} disabled={run.isPending} onClick={() => run.mutate()}>{run.isPending ? "Aranıyor" : "Farkı ara"}</button>
      </div>
    );
  }
  if (result.status === "insufficient_data") {
    return <p className="text-[15px] leading-6 text-ink-2">Yeterli örnek yok: {num(result.n_wins)} kazanan ve {num(result.n_fails)} kaybeden var, her birinden en az {result.min_required?.wins ?? 5} gerekiyor.</p>;
  }
  if (result.status === "error") return <p className="text-[15px] text-down">İnceleme tamamlanamadı: {result.error} {result.note}</p>;
  const refine = result.recommended_refinement;
  return (
    <div className="space-y-4">
      {refine ? (
        <>
          <p className="text-[16px] leading-7">{refine.rule}</p>
          <Figures>
            <Figure label="Kurtarılan kazanç" value={num(refine.expected.wins_rescued)} tone="text-up" />
            <Figure label="Geri gelen kayıp" value={num(refine.expected.fails_re_allowed)} tone="text-down" />
            <Figure label="Yeni isabet" value={refine.expected.new_precision_pct == null ? "—" : `%${num(refine.expected.new_precision_pct, 1)}`} />
            <Figure label="Engelleme gücü kaybı" value={`%${num(refine.expected.fail_block_efficacy_loss_pct, 1)}`} />
          </Figures>
          <code className="block overflow-x-auto rounded-2xl bg-well p-4 text-[14px]">{`${refine.extra_predicate.field} ${refine.extra_predicate.op} ${JSON.stringify(refine.extra_predicate.value)}`}</code>
        </>
      ) : <p className="text-[15px] text-ink-2">Kuralı iyileştirecek net bir işaret bulunamadı.</p>}
      {!!result.discriminators_top?.length && (
        <More title="Bulunan işaretler">
          <ul className="space-y-3">
            {result.discriminators_top.map((d) => (
              <li key={d.feature} className="text-[15px] leading-6">
                <span className="break-all font-medium">{d.feature} {d.type === "numeric" ? `${d.direction === "above" ? ">" : "<"} ${num(d.threshold, 2)}` : `= ${d.category}`}</span>
                <span className="block text-ink-2">
                  {d.type === "numeric" && `Kazananlarda ortalama ${num(d.win_mean, 2)}, kaybedenlerde ${num(d.fail_mean, 2)}. `}
                  Ayırma gücü %{num(d.separation * 100, 1)}. {d.wins_in_rescue} kazanç kurtarır, {d.fails_re_allowed} kayıp geri gelir.
                </span>
              </li>
            ))}
          </ul>
        </More>
      )}
    </div>
  );
}

function Result({ sim, id }: { sim: SimulatedMetric; id: string }) {
  const { deltas: d, original: o, simulated: s } = sim;
  const v = VERDICT[d.verdict ?? "mixed"] ?? VERDICT.mixed;
  const losses = d.blocked_was_loss ?? 0;
  const wins = d.blocked_was_win ?? 0;
  const r = d.robustness;
  const seen = d.training_window_days ?? 7;
  return (
    <div className="space-y-5">
      <p className={`text-[17px] font-medium leading-7 ${v.tone}`}>{v.text}</p>
      <Figures>
        <Figure label="Kazanma oranı" value={d.win_rate_pp == null ? "—" : `${signed(d.win_rate_pp, 1)} puan`} tone={goodBad(d.win_rate_pp)} note={`%${num(o.win_rate, 1)} iken %${num(s.win_rate, 1)}`} />
        <Figure label="Kazanç (pip)" value={signed(d.pnl_pips, 1)} tone={goodBad(d.pnl_pips)} note={`${num(o.total_pnl_pips, 1)} iken ${num(s.total_pnl_pips, 1)}`} />
        <Figure label="En büyük düşüş (pip)" value={signed(d.max_drawdown_pp, 1)} tone={goodBad(d.max_drawdown_pp == null ? null : -d.max_drawdown_pp)} note={`${num(o.max_drawdown_pips, 1)} iken ${num(s.max_drawdown_pips, 1)}`} />
        <Figure label="Engellenen işlem" value={num(d.n_signals_blocked ?? 0)} note={`${losses} kayıp, ${wins} kazanç`} />
      </Figures>
      <p className="text-[15px] leading-6 text-ink-2">
        Son {sim.window_days} gündeki {num(o.n_signals ?? 0)} işlemle denendi.
        {d.selectivity_pct != null && losses + wins > 0 && ` Engellediklerinin %${num(d.selectivity_pct, 1)} kadarı gerçekten kayıptı.`}
        {r && ` ${ROBUST[r.status] ?? ROBUST.insufficient_data}`}
      </p>
      {d.selectivity_label && d.selectivity_label !== "clean" && wins >= 5 && <Deeper id={id} />}
      <More title="Sayıların ayrıntısı">
        <div className="space-y-2 text-[15px] leading-6 text-ink-2">
          {s.ci_low_pct != null && s.ci_high_pct != null && <p>Kazanma oranı büyük olasılıkla %{num(s.ci_low_pct, 1)} ile %{num(s.ci_high_pct, 1)} arasında (yüzde 95 güven).</p>}
          {d.profit_factor_delta != null && <p>Kâr katsayısı değişimi {signed(d.profit_factor_delta, 2)}.</p>}
          {r && <p>Modelin gördüğü {seen} günde {signed(r.in_sample_winrate_delta, 2)} puan ({d.in_sample?.n_signals ?? 0} işlem), görmediği {sim.window_days - seen} günde {signed(r.oos_winrate_delta, 2)} puan ({d.out_of_sample?.n_signals ?? 0} işlem). Oran {num(r.robustness_ratio, 2)}.</p>}
          {r?.interpretation && <p>{r.interpretation}</p>}
          {sim.fixes_skipped?.length > 0 && <p>{sim.fixes_skipped.length} düzeltme denenemedi, elle bakmak gerekiyor: {sim.fixes_skipped.map((f) => f.type).join(", ")}.</p>}
        </div>
      </More>
    </div>
  );
}

export default function Simulation({ proposal: p }: { proposal: Proposal }) {
  const qc = useQueryClient();
  const run = useMutation({
    mutationFn: () => aiOps.simulate(p.id, 60),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["ai-ops-proposals"] });
      void qc.invalidateQueries({ queryKey: ["ai-ops-proposal", p.id] });
    },
    onError: (e) => toast.error(`Deneme çalışmadı: ${errorText(e)}`),
  });
  const sim = p.simulated_metric;
  const manual = sim?.status === "manual_review_required";
  const failed = !!sim && (sim.status === "error" || sim.error === "no_historical_signals_in_window");
  return (
    <section className="rounded-2xl bg-raised/60 p-4 md:p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h3 className="font-display !text-[19px] !font-bold">Geçmişte denesek ne olurdu?</h3>
        {!manual && <button type="button" className={SMALL} disabled={run.isPending} onClick={() => run.mutate()}>{run.isPending ? "Deneniyor" : sim ? "Yeniden dene" : "Şimdi dene"}</button>}
      </div>
      {!sim ? <p className="text-[15px] text-ink-2">Bu öneri henüz geçmiş işlemlerle denenmedi.</p>
        : manual ? <p className="text-[15px] leading-6 text-ink-2">Bu tür bir değişiklik geçmişle denenemiyor. Uygulandıktan sonra 7 gün canlı izlenir.</p>
        : failed ? <p className="text-[15px] leading-6 text-down">{sim.error === "no_historical_signals_in_window" ? "Bu dönemde denenecek işlem yok." : `Deneme tamamlanamadı: ${sim.error ?? "bilinmeyen hata"}`}</p>
        : <Result sim={sim} id={p.id} />}
    </section>
  );
}
