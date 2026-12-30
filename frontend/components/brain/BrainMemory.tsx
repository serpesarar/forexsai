"use client";

/** Beynin bildikleri: aranabilir liste, her bilginin bağlantıları kendi penceresinde. */
import { AnimatePresence } from "framer-motion";
import { ChevronRight } from "lucide-react";
import { useMemo, useState } from "react";
import { Figure, Figures, num, signed, symbolName, SYMBOLS, Tag } from "@/components/ai-ops/shared";
import { Choice, FIELD, StateMessage } from "@/components/ui/PageShell";
import { Sheet } from "@/components/ui/Sheet";
import type { BrainEdgeItem, BrainNodeItem } from "@/lib/api/secondBrain";

const TYPE: Record<string, string> = {
  strategy: "Kural", regime: "Piyasa durumu", symbol: "Piyasa", danger_zone: "Tehlike", lesson: "Ders", news_event: "Haber",
};
const RELATION: Record<string, string> = {
  PERFORMS_IN: "burada işe yarıyor", FAILS_IN: "burada işe yaramıyor", GUARDS: "burayı koruyor", LEARNED_FROM: "buradan öğrenildi",
};
const STATUS: Record<string, { label: string; tone: string }> = {
  LIVE: { label: "Canlı", tone: "bg-up/15 text-up" },
  SHADOW: { label: "Denemede", tone: "bg-info/15 text-info" },
  ALERT: { label: "Dikkat", tone: "bg-warn/15 text-warn" },
  GRAVEYARD: { label: "Elendi", tone: "bg-down/15 text-down" },
  ACTIVE: { label: "Geçerli", tone: "bg-overlay text-ink-2" },
};
const statusOf = (n: BrainNodeItem) => STATUS[n.status] ?? { label: n.status, tone: "bg-overlay text-ink-2" };
const PAGE = 20;

function NodeSheet({ node, nodes, edges, onOpen, onClose }: {
  node: BrainNodeItem; nodes: Map<string, BrainNodeItem>; edges: BrainEdgeItem[]; onOpen: (id: string) => void; onClose: () => void;
}) {
  const links = edges.filter((e) => e.source_id === node.id || e.target_id === node.id);
  const m = node.metrics ?? {};
  const s = statusOf(node);
  return (
    <Sheet title={<span className="min-w-0 [overflow-wrap:anywhere]">{node.label}</span>} badge={<Tag tone={s.tone}>{s.label}</Tag>} onClose={onClose}>
      <div className="space-y-6 overflow-y-auto px-5 pb-6 md:px-6">
        <p className="break-words text-[16px] leading-7">{node.summary}</p>
        {(m.wr != null || m.avg_r != null || m.n != null) && (
          <Figures>
            {m.wr != null && <Figure label="Kazanma oranı" value={`%${num(Number(m.wr) * 100, 1)}`} />}
            {m.avg_r != null && <Figure label="Ortalama (R)" value={signed(Number(m.avg_r), 2)} />}
            {m.n != null && <Figure label="Deneme" value={num(Number(m.n))} />}
            <Figure label="Kanıt notu" value={node.evidence_class} />
          </Figures>
        )}
        {links.length > 0 && (
          <div>
            <h3 className="mb-2 font-display !text-[19px] !font-bold">Neyle bağlantılı?</h3>
            <ul>
              {links.map((e) => {
                const other = nodes.get(e.source_id === node.id ? e.target_id : e.source_id);
                return other && (
                  <li key={e.id}>
                    <button type="button" onClick={() => onOpen(other.id)} className="flex min-h-[52px] w-full items-center gap-3 rounded-2xl px-3 py-2 text-left hover:bg-raised">
                      <span className="min-w-0 flex-1">
                        <span className="block text-[16px] [overflow-wrap:anywhere]">{other.label}</span>
                        <span className="block text-[15px] text-ink-2">{RELATION[e.relation] ?? e.relation}</span>
                      </span>
                      <ChevronRight size={20} className="shrink-0 text-ink-2" aria-hidden />
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </div>
    </Sheet>
  );
}

export default function BrainMemory({ nodes, edges }: { nodes: BrainNodeItem[]; edges: BrainEdgeItem[] }) {
  const [query, setQuery] = useState("");
  const [symbol, setSymbol] = useState("all");
  const [status, setStatus] = useState("all");
  const [limit, setLimit] = useState(PAGE);
  const [open, setOpen] = useState<string | null>(null);
  const byId = useMemo(() => new Map(nodes.map((n) => [n.id, n])), [nodes]);
  const q = query.trim().toLocaleLowerCase("tr");
  const shown = nodes.filter((n) =>
    (symbol === "all" || n.symbol === symbol) && (status === "all" || n.status === status) &&
    (!q || `${n.label} ${n.summary}`.toLocaleLowerCase("tr").includes(q)));
  const node = open ? byId.get(open) : undefined;
  return (
    <div className="space-y-5">
      <label className="block max-w-xl text-[15px] text-ink-2">Bildiklerinde ara
        <input type="search" value={query} onChange={(e) => { setQuery(e.target.value); setLimit(PAGE); }} className={`${FIELD} mt-1.5`} />
      </label>
      <div className="flex flex-wrap gap-5">
        <Choice<string> label="Piyasa" value={symbol} onChange={(v) => { setSymbol(v); setLimit(PAGE); }}
          options={[{ value: "all", label: "Hepsi" }, ...Object.entries(SYMBOLS).map(([value, label]) => ({ value, label }))]} />
        <Choice<string> label="Durum" value={status} onChange={(v) => { setStatus(v); setLimit(PAGE); }}
          options={[{ value: "all", label: "Hepsi" }, ...["LIVE", "SHADOW", "ALERT", "GRAVEYARD"].map((k) => ({ value: k, label: STATUS[k].label }))]} />
      </div>
      <p className="text-[15px] text-ink-2" role="status">{shown.length} bilgi</p>
      {shown.length === 0 ? <StateMessage>Aradığını bulamadık.</StateMessage> : (
        <ul className="grid gap-3 md:grid-cols-2">
          {shown.slice(0, limit).map((n) => {
            const s = statusOf(n);
            return (
              <li key={n.id} className="min-w-0">
                <button type="button" onClick={() => setOpen(n.id)} className="h-full w-full rounded-3xl bg-panel px-5 py-4 text-left hover:bg-raised">
                  <span className="mb-1 flex flex-wrap items-center gap-2 text-[15px] text-ink-2">
                    <Tag tone={s.tone}>{s.label}</Tag>
                    {TYPE[n.node_type] ?? n.node_type}{n.symbol && n.node_type !== "symbol" ? `, ${symbolName(n.symbol)}` : ""}
                  </span>
                  <span className="block font-display text-[18px] font-bold [overflow-wrap:anywhere]">{n.label}</span>
                  <span className="mt-1 line-clamp-2 text-[15px] leading-6 text-ink-2 [overflow-wrap:anywhere]">{n.summary}</span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
      {shown.length > limit && (
        <button type="button" onClick={() => setLimit(limit + PAGE)} className="min-h-[48px] w-full rounded-full bg-raised text-[16px] font-semibold hover:bg-overlay">Daha fazla göster</button>
      )}
      <AnimatePresence>
        {node && <NodeSheet key="bilgi" node={node} nodes={byId} edges={edges} onOpen={setOpen} onClose={() => setOpen(null)} />}
      </AnimatePresence>
    </div>
  );
}
