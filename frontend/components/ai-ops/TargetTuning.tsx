"use client";

/** Kâr al / zarar durdur mesafesi önerileri. */
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "@/components/evolution/toast";
import { LoadingRows, Pills, PRIMARY, SECONDARY, StateMessage } from "@/components/ui/PageShell";
import { aiOps, type TpSlRecommendation } from "@/lib/api/aiOps";
import { errorText, Figure, Figures, goodBad, More, num, SEVERITY, signed, SMALL, STATUS, symbolName, Tag, when } from "./shared";

const DIR = { BUY: "alışlarda", SELL: "satışlarda" };
const LEVELS = ["p25", "p50", "p70", "p80", "p90", "p95"];

function Spread({ title, stats }: { title: string; stats: Record<string, number> | null }) {
  return (
    <div>
      <p className="mb-1 text-[15px] font-medium">{title}</p>
      <p className="text-[15px] leading-6 text-ink-2">{LEVELS.map((k) => `%${k.slice(1)}: ${num(stats?.[k])}`).join(", ")}</p>
    </div>
  );
}

function Card({ rec: r, onApply, onReject, busy }: { rec: TpSlRecommendation; onApply: () => void; onReject: () => void; busy: boolean }) {
  const sev = SEVERITY[r.severity] ?? SEVERITY.none;
  return (
    <li className="space-y-5 rounded-3xl bg-panel px-5 py-5 md:px-6">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="min-w-0 flex-1 basis-48 font-display !text-[19px] !font-bold">{symbolName(r.symbol)} {r.direction ? DIR[r.direction] : "iki yönde"}</h3>
        <Tag tone={sev.tone}>{sev.label}</Tag>
        {r.status !== "pending" && <Tag tone="bg-overlay text-ink-2">{STATUS[r.status]}</Tag>}
      </div>
      <Figures>
        <Figure label="Kâr al (pip)" value={num(r.recommended_tp_pips)} note={`Şimdi ${num(r.current_tp_pips)}`} />
        <Figure label="Zarar durdur (pip)" value={num(r.recommended_sl_pips)} note={`Şimdi ${num(r.current_sl_pips)}`} />
        <Figure label="Beklenen fark (pip)" value={signed(r.expected_pnl_delta_pips)} tone={goodBad(r.expected_pnl_delta_pips)} />
        <Figure label="İncelenen işlem" value={num(r.sample_size)} />
      </Figures>
      <More title="Neden bu mesafeler?">
        <div className="space-y-4">
          {r.reasoning && <p className="break-words text-[16px] leading-7">{r.reasoning}</p>}
          <Spread title="İşlemler lehte en fazla ne kadar gitti? (pip)" stats={r.mfe_distribution} />
          <Spread title="İşlemler aleyhte en fazla ne kadar gitti? (pip)" stats={r.mae_distribution} />
          {!!r.per_tp_level_simulated?.length && (
            <div>
              <p className="mb-1 text-[15px] font-medium">Şimdiki hedefler</p>
              <ul className="space-y-1 text-[15px] leading-6 text-ink-2">
                {r.per_tp_level_simulated.map((l) => <li key={l.name}>{l.name}: {l.tp_pips} / {l.sl_pips}, {l.wins} kazanç, {l.losses} kayıp, {l.timeouts} süresi dolan, isabet %{num(l.win_rate, 1)}, net <span className={goodBad(l.net_pnl)}>{signed(l.net_pnl, 1)}</span></li>)}
              </ul>
            </div>
          )}
          {!!r.grid_top5?.length && (
            <div>
              <p className="mb-1 text-[15px] font-medium">En iyi sonuç veren beş ikili{r.grid_dim ? ` (${r.grid_dim.tp_candidates * r.grid_dim.sl_candidates} deneme)` : ""}</p>
              <ol className="list-decimal space-y-1 pl-5 text-[15px] leading-6 text-ink-2">
                {r.grid_top5.map((g, i) => <li key={i}>{g.tp} / {g.sl}, net {signed(g.net_pnl, 1)}, isabet %{num(g.win_rate, 1)}, kazanç/risk {num(g.rr_ratio, 2)}</li>)}
              </ol>
            </div>
          )}
        </div>
      </More>
      {r.status === "pending" ? (
        <div>
          <p className="mb-3 text-[15px] leading-6 text-ink-2">Bu düğme ayarı kendisi değiştirmez. Önce target_config.py dosyasını güncelle, sonra işaretle.</p>
          <div className="flex flex-wrap gap-3">
            <button type="button" disabled={busy} onClick={onApply} className={PRIMARY}>Uyguladım</button>
            <button type="button" disabled={busy} onClick={onReject} className={SECONDARY}>Reddet</button>
          </div>
        </div>
      ) : (r.applied_at ?? r.reviewed_at) && <p className="text-[15px] text-ink-2">{when((r.applied_at ?? r.reviewed_at) as string)}</p>}
    </li>
  );
}

export default function TargetTuning({ askReason }: { askReason: (send: (reason: string) => void) => void }) {
  const qc = useQueryClient();
  const [all, setAll] = useState(false);
  const list = useQuery({ queryKey: ["tp-sl-list", all], queryFn: () => aiOps.tpSlList({ status: all ? undefined : "pending", limit: 60 }), refetchInterval: 120000 });
  const refresh = () => void qc.invalidateQueries({ queryKey: ["tp-sl-list"] });
  const run = useMutation({
    mutationFn: () => aiOps.tpSlRun(60),
    onSuccess: () => toast.success("Hesaplama başladı, bir dakika içinde sonuçlar gelir."),
    onError: (e) => toast.error(`Başlatılamadı: ${errorText(e)}`),
  });
  const apply = useMutation({
    mutationFn: (id: string) => aiOps.tpSlApply(id, { reviewer: "user" }),
    onSuccess: () => { refresh(); toast.success("Uygulandı olarak işaretlendi."); },
    onError: (e) => toast.error(`İşaretlenemedi: ${errorText(e)}`),
  });
  const reject = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => aiOps.tpSlReject(id, { reason, reviewer: "user" }),
    onSuccess: () => { refresh(); toast.success("Reddedildi."); },
    onError: (e) => toast.error(`Reddedilemedi: ${errorText(e)}`),
  });
  const recs = (list.data?.recommendations ?? []).filter((r) => all || r.severity !== "none");
  return (
    <div className="space-y-5">
      <p className="max-w-2xl text-[16px] leading-7 text-ink-2">Geçmiş işlemlere bakarak kâr al ve zarar durdur mesafeleri için daha iyi değerler arıyoruz.</p>
      <div className="flex flex-wrap items-center gap-3">
        <Pills<string> label="Göster" value={all ? "all" : "open"} onChange={(v) => setAll(v === "all")} options={[{ value: "open", label: "Bekleyen" }, { value: "all", label: "Hepsi" }]} />
        <button type="button" className={SMALL} disabled={run.isPending} onClick={() => run.mutate()}>Yeniden hesapla</button>
      </div>
      {list.isLoading ? <LoadingRows rows={3} />
        : list.isError ? <StateMessage mood="worried" action={<button type="button" className={PRIMARY} onClick={() => void list.refetch()}>Yeniden dene</button>}>Mesafe önerilerini alamadık.</StateMessage>
        : recs.length === 0 ? <StateMessage>Şimdilik değişiklik önerisi yok. Yeterince işlem birikince burada görünür.</StateMessage>
        : <ul className="space-y-4">{recs.map((r) => <Card key={r.id} rec={r} busy={apply.isPending || reject.isPending} onApply={() => apply.mutate(r.id)} onReject={() => askReason((reason) => reject.mutate({ id: r.id, reason }))} />)}</ul>}
    </div>
  );
}
