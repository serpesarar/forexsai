"use client";

import { ChevronDown } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { PRIMARY, SECONDARY } from "@/components/ui/PageShell";
import { aiOps, type Proposal } from "@/lib/api/aiOps";
import Simulation from "./Simulation";
import { Figure, Figures, More, num, SEVERITY, STATUS, symbolName, Tag, when } from "./shared";

const RISK = { low: "Riski düşük", medium: "Riski orta", high: "Riski yüksek" };

export default function ProposalCard({ proposal: p, open, onToggle, onApprove, onReject, busy }: {
  proposal: Proposal; open: boolean; onToggle: () => void; onApprove: () => void; onReject: () => void; busy: boolean;
}) {
  const sev = SEVERITY[p.severity] ?? SEVERITY.low;
  const fixes = Array.isArray(p.proposed_fixes) ? p.proposed_fixes : [];
  const detail = useQuery({ queryKey: ["ai-ops-proposal", p.id], queryFn: () => aiOps.getProposal(p.id), enabled: open });
  const c = detail.data?.cluster;
  return (
    <li className="rounded-3xl bg-panel">
      <button type="button" aria-expanded={open} onClick={onToggle} className="flex w-full items-start gap-3 rounded-3xl px-5 py-5 text-left md:px-6">
        <span className="min-w-0 flex-1">
          <span className="mb-2 flex flex-wrap items-center gap-2">
            <Tag tone={sev.tone}>{sev.label}</Tag>
            {p.status !== "pending" && <Tag tone="bg-overlay text-ink-2">{STATUS[p.status]}</Tag>}
            <span className="text-[15px] text-ink-2">{when(p.created_at)}</span>
          </span>
          <span className="block font-display text-[19px] font-bold">{symbolName(p.symbol)} <span className="break-words text-ink-2">{p.model_type}</span></span>
          <span className={`mt-1 block break-words text-[16px] leading-7 ${open ? "" : "line-clamp-2"}`}>{p.root_cause ?? "Neden yazılmamış."}</span>
        </span>
        <ChevronDown size={22} aria-hidden className={`mt-1 shrink-0 text-ink-2 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <div className="space-y-6 px-5 pb-6 md:px-6">
          <Simulation proposal={p} />
          <section>
            <h3 className="mb-3 font-display !text-[19px] !font-bold">Ne değişsin?</h3>
            {fixes.length === 0 && <p className="text-[15px] text-ink-2">Somut bir değişiklik önerilmemiş.</p>}
            <ol className="space-y-4">
              {fixes.map((f, i) => (
                <li key={i} className="rounded-2xl bg-raised/60 p-4">
                  <p className="break-words text-[16px] leading-7">{f.description}</p>
                  <p className={`mt-1 text-[15px] ${f.risk === "high" ? "text-down" : "text-ink-2"}`}>{RISK[f.risk] ?? f.risk}{f.estimated_impact ? `. Beklenen etki: ${f.estimated_impact}` : ""}</p>
                  {f.implementation_hint && <More title="Nasıl yapılır?"><pre className="overflow-x-auto whitespace-pre-wrap break-words rounded-2xl bg-well p-4 text-[14px] leading-6">{f.implementation_hint}</pre></More>}
                </li>
              ))}
            </ol>
          </section>
          {detail.isError && <p className="text-[15px] text-down">Hatanın ayrıntısı alınamadı.</p>}
          {c && (
            <section>
              <h3 className="mb-3 font-display !text-[19px] !font-bold">Hangi hatadan çıktı?</h3>
              <Figures>
                <Figure label="Benzer işlem" value={num(c.sample_size)} />
                <Figure label="Kazanma oranı" value={`%${num(c.win_rate, 1)}`} />
                <Figure label="Toplam (pip)" value={num(c.total_pnl_pips, 1)} tone={c.total_pnl_pips < 0 ? "text-down" : "text-up"} />
                <Figure label="Ortalama güven" value={`%${num(c.avg_confidence, 1)}`} />
              </Figures>
              <More title="Teknik imza">
                <code className="block break-all rounded-2xl bg-well p-4 text-[14px]">{c.cluster_signature}</code>
                {c.common_tags?.length > 0 && <p className="mt-2 break-words text-[15px] text-ink-2">{c.common_tags.join(", ")}</p>}
              </More>
            </section>
          )}
          {p.alternative_explanations?.length > 0 && (
            <More title="Başka ne olabilir?"><ul className="list-disc space-y-2 pl-5 text-[15px] leading-6 text-ink-2">{p.alternative_explanations.map((a, i) => <li key={i}>{a}</li>)}</ul></More>
          )}
          {p.status !== "pending" && p.reviewed_at && <p className="text-[15px] text-ink-2">{when(p.reviewed_at)} tarihinde incelendi.</p>}
          <div className="flex flex-wrap items-center gap-3">
            {p.status === "pending" && (
              <>
                <button type="button" disabled={busy} onClick={onApprove} className={PRIMARY}>Onayla ve GitHub&apos;a iş aç</button>
                <button type="button" disabled={busy} onClick={onReject} className={SECONDARY}>Reddet</button>
              </>
            )}
            {p.pr_url && <a href={p.pr_url} target="_blank" rel="noreferrer" className="inline-flex min-h-[44px] items-center text-[16px] font-medium text-info underline underline-offset-4">GitHub&apos;da gör</a>}
          </div>
        </div>
      )}
    </li>
  );
}
