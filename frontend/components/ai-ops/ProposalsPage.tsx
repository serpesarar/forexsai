"use client";

/** Yapay zekânın hatalardan çıkardığı iyileştirme önerileri. Onay olmadan hiçbir kod değişmez. */
import { AnimatePresence } from "framer-motion";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast, Toaster } from "@/components/evolution/toast";
import { Choice, Details, FIELD, LoadingRows, PageShell, Pills, PRIMARY, SECONDARY, StateMessage } from "@/components/ui/PageShell";
import { Sheet } from "@/components/ui/Sheet";
import { aiOps, type AutoDecision, type ProposalStatus } from "@/lib/api/aiOps";
import ProposalCard from "./ProposalCard";
import TargetTuning from "./TargetTuning";
import { errorText, num, SMALL, STATUS, SYMBOLS, when } from "./shared";

type Tab = "ideas" | "targets";
type StatusFilter = ProposalStatus | "all";
const STATUSES: StatusFilter[] = ["pending", "approved", "rejected", "implemented", "all"];
const GITHUB_HELP: Record<string, string> = {
  no_token: "Railway ayarlarında GITHUB_TOKEN tanımlı değil.",
  token_invalid_or_expired: "GitHub anahtarının süresi dolmuş ya da geçersiz.",
  token_lacks_issues_write_permission: "GitHub anahtarının iş açma (Issues) izni yok.",
  repo_not_found_or_token_no_access: "GitHub anahtarı bu depoya erişemiyor. GITHUB_REPO ayarını kontrol et.",
  github_validation_error: "GitHub işin başlığını ya da metnini kabul etmedi.",
  network_error: "GitHub'a bağlanılamadı.",
};

function ReasonSheet({ onSend, onClose }: { onSend: (reason: string) => void; onClose: () => void }) {
  const [reason, setReason] = useState("");
  return (
    <Sheet title="Neden reddediyorsun?" onClose={onClose}>
      <form className="space-y-4 px-5 pb-6 md:px-6" onSubmit={(e) => { e.preventDefault(); onSend(reason.trim()); }}>
        <label className="block text-[15px] text-ink-2">İstersen kısaca yaz, sonraki öneriler için kaydedilir.
          <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={3} className={`${FIELD} mt-2 py-3`} />
        </label>
        <div className="flex flex-wrap gap-3">
          <button type="submit" className={PRIMARY}>Reddet</button>
          <button type="button" onClick={onClose} className={SECONDARY}>Vazgeç</button>
        </div>
      </form>
    </Sheet>
  );
}

export default function ProposalsPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<Tab>("ideas");
  const [status, setStatus] = useState<StatusFilter>("pending");
  const [auto, setAuto] = useState<AutoDecision | "all">("all");
  const [symbol, setSymbol] = useState("all");
  const [min, setMin] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const [rejecting, setRejecting] = useState<{ send: (reason: string) => void } | null>(null);
  const askReason = (send: (reason: string) => void) => setRejecting({ send });

  const stats = useQuery({ queryKey: ["ai-ops-stats"], queryFn: () => aiOps.stats(), refetchInterval: 60000 });
  const mining = useQuery({ queryKey: ["ai-ops-mining-status"], queryFn: () => aiOps.miningStatus(), refetchInterval: 120000 });
  const triage = useQuery({ queryKey: ["ai-ops-auto-triage-stats"], queryFn: () => aiOps.autoTriageStats(), refetchInterval: 60000 });
  const proposals = useQuery({
    queryKey: ["ai-ops-proposals", status, symbol, auto],
    queryFn: () => aiOps.listProposals({
      ...(status === "all" ? {} : { status }), ...(symbol === "all" ? {} : { symbol }), ...(auto === "all" ? {} : { auto_decision: auto }), limit: 100,
    }),
    refetchInterval: 60000,
  });
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["ai-ops-proposals"] });
    void qc.invalidateQueries({ queryKey: ["ai-ops-stats"] });
  };
  const failed = (e: unknown) => toast.error(`Olmadı: ${errorText(e)}`);
  const run = useMutation({ mutationFn: () => aiOps.manualRun(7), onSuccess: () => toast.success("Son 7 güne bakılıyor, birkaç dakika içinde öneriler gelir."), onError: failed });
  const mine = useMutation({ mutationFn: () => aiOps.triggerMining(60), onSuccess: () => toast.success("Kurallar yenileniyor, birkaç dakika sürer."), onError: failed });
  const sort = useMutation({ mutationFn: () => aiOps.autoTriageRun(500), onSuccess: () => toast.success("Öneriler ayrılıyor, birkaç dakika sürer."), onError: failed });
  const approve = useMutation({
    mutationFn: (id: string) => aiOps.approve(id, { create_github_issue: true, reviewer: "user" }),
    onSuccess: (d) => {
      refresh();
      if (d.issue_url) {
        toast.success("Onaylandı, GitHub'da iş açıldı.");
        window.open(d.issue_url, "_blank", "noopener");
      } else {
        toast.error(`Onaylandı ama GitHub'da iş açılamadı. ${d.github_error ? GITHUB_HELP[d.github_error.reason] ?? d.github_error.detail : ""}`);
      }
    },
    onError: failed,
  });
  const reject = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => aiOps.reject(id, { reason, reviewer: "user" }),
    onSuccess: () => { refresh(); toast.success("Reddedildi."); },
    onError: failed,
  });

  const all = proposals.data?.proposals ?? [];
  const list = all.filter((p) => (p.simulated_metric?.original?.n_signals || p.pre_change_metric?.sample_size || 0) >= min);
  const waiting = stats.data?.by_status?.pending;
  const m = mining.data;
  const minedAt = m?.latest_run?.generated_at ?? m?.local_generated_at;
  const counts = triage.data?.counts ?? {};
  const withCount = (label: string, n: number | undefined) => (n ? `${label} (${n})` : label);

  return (
    <PageShell
      title="Yapay zekâ önerileri" back={{ href: "/admin", label: "Yönetim" }}
      subtitle={`${waiting ? `${waiting} öneri kararını bekliyor. ` : ""}Sen onaylamadan hiçbir şey değişmez.`}
      actions={<button type="button" className={PRIMARY} disabled={run.isPending} onClick={() => run.mutate()}>Yeni öneri ara</button>}
    >
      <Toaster />
      <div className="mb-6"><Pills<Tab> label="Bölüm" value={tab} onChange={setTab} options={[{ value: "ideas", label: "Öneriler" }, { value: "targets", label: "Hedef mesafeleri" }]} /></div>
      {tab === "targets" ? <TargetTuning askReason={askReason} /> : (
        <div className="space-y-5">
          <Pills<StatusFilter> label="Durum" value={status} onChange={setStatus} options={STATUSES.map((s) => ({ value: s, label: s === "all" ? "Hepsi" : withCount(STATUS[s], stats.data?.by_status?.[s]) }))} />
          <Details title="Daraltma ve bakım">
            <div className="space-y-5">
              <Choice<string> label="Piyasa" value={symbol} onChange={setSymbol} options={[{ value: "all", label: "Hepsi" }, ...Object.entries(SYMBOLS).map(([value, label]) => ({ value, label }))]} />
              <Choice<AutoDecision | "all"> label="Sistemin ön görüşü" value={auto} onChange={setAuto} options={[
                { value: "all", label: "Hepsi" }, { value: "auto_apply", label: withCount("Uygulanabilir", counts.auto_apply) },
                { value: "human_review", label: withCount("Sen bakmalısın", counts.human_review) }, { value: "auto_reject", label: withCount("Elenmiş", counts.auto_reject) },
              ]} />
              <Choice<number> label="En az kaç işleme dayansın?" value={min} onChange={setMin} options={[0, 10, 20, 50].map((n) => ({ value: n, label: n ? String(n) : "Fark etmez" }))} />
              <div className="flex flex-wrap items-center gap-3">
                <p className="min-w-0 flex-1 basis-60 text-[15px] leading-6 text-ink-2">
                  {m && `${num(m.latest_run?.rules_count ?? m.local_rules_count ?? 0)} kural kullanılıyor, ${minedAt ? `son yenileme ${when(minedAt)}` : "henüz yenilenmedi"}. `}
                  {counts.untriaged ? `${counts.untriaged} öneri henüz ayrılmadı.` : ""}
                </p>
                <button type="button" className={SMALL} disabled={mine.isPending} onClick={() => mine.mutate()}>Kuralları yenile</button>
                <button type="button" className={SMALL} disabled={sort.isPending} onClick={() => sort.mutate()}>Önerileri ayır</button>
              </div>
            </div>
          </Details>
          {proposals.isLoading ? <LoadingRows rows={4} />
            : proposals.isError ? <StateMessage mood="worried" action={<button type="button" className={PRIMARY} onClick={() => void proposals.refetch()}>Yeniden dene</button>}>Önerileri alamadık.</StateMessage>
            : list.length === 0 ? <StateMessage>{status === "pending" ? "Bekleyen öneri yok. Benzer hatalar birikince burada görünür." : "Bu seçimde öneri yok."}</StateMessage>
            : <ul className="space-y-4">{list.map((p) => (
                <ProposalCard key={p.id} proposal={p} open={open === p.id} onToggle={() => setOpen(open === p.id ? null : p.id)} busy={approve.isPending || reject.isPending}
                  onApprove={() => approve.mutate(p.id)} onReject={() => askReason((reason) => reject.mutate({ id: p.id, reason }))} />
              ))}</ul>}
        </div>
      )}
      <AnimatePresence>
        {rejecting && <ReasonSheet onClose={() => setRejecting(null)} onSend={(reason) => { rejecting.send(reason); setRejecting(null); }} />}
      </AnimatePresence>
    </PageShell>
  );
}
