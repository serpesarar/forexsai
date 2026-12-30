"use client";

/**
 * Sistem Haritası — tüm motor/ajan/servislerin kategorili kataloğu.
 * "Sistemde ne var, ne iş yapıyor, canlı mı" tek bakışta.
 */

import { useMemo, useState, type ReactNode } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Bot, BrainCircuit, ChevronDown, Cpu, Database, GraduationCap, Network, Shield, Wrench } from "lucide-react";

import { type RegistryComponent, useRegistry } from "@/lib/api/evolution";
import DataFlowRibbon from "./DataFlowRibbon";
import { EmptyState, GlassCard, Section, catLabel, cx, stagger } from "./ui";

const CAT_ICONS: Record<string, ReactNode> = {
  signal_engine: <Cpu size={15} />,
  agent: <BrainCircuit size={15} />,
  learning: <GraduationCap size={15} />,
  gate: <Shield size={15} />,
  data: <Database size={15} />,
  bot: <Bot size={15} />,
  infra: <Wrench size={15} />,
};

const CAT_COLORS: Record<string, string> = {
  signal_engine: "#A6C1FF",
  agent: "#A6C1FF",
  learning: "#7FDCA6",
  gate: "#FF9184",
  data: "#A6C1FF",
  bot: "#F2A277",
  infra: "#D6C6CF",
};

function ComponentCard({ comp, index }: { comp: RegistryComponent; index: number }) {
  const [open, setOpen] = useState(false);
  const color = CAT_COLORS[comp.category] ?? "#D6C6CF";

  return (
    <motion.button
      {...stagger(index)}
      layout
      onClick={() => setOpen(!open)}
      className="w-full rounded-2xl bg-raised p-3.5 text-left transition hover:border-line/10 hover:bg-raised"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="flex items-center gap-2.5 text-[15px] font-semibold text-ink">
          <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: color }} />
          {comp.name}
        </span>
        <ChevronDown size={14} className={cx("shrink-0 text-ink-2 transition-transform", open && "rotate-180")} />
      </div>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.22 }} className="overflow-hidden">
            <p className="mt-2.5 text-[15px] leading-relaxed text-ink-2">{comp.purpose}</p>
            <p className="mt-2 tabular-nums text-[14px] text-ink-2">{comp.file}</p>
            {comp.agents && comp.agents.length > 0 && (
              <div className="mt-2.5 space-y-1 rounded-xl bg-info/[0.06] p-2.5">
                <p className="text-[14px] font-semibold text-info">İçinde çalışanlar</p>
                {comp.agents.map((a) => (
                  <p key={a.id} className="text-[14px] text-ink-2">
                    <span className="font-medium text-ink-2">{a.id}</span> — {a.role}
                  </p>
                ))}
              </div>
            )}
            <p className="mt-2.5 text-[14px] text-ink-2">
              <span className="font-semibold text-ink-2">Çalıştığını nereden anlarız:</span> {comp.status_hint}
            </p>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.button>
  );
}

export default function SystemMap() {
  const { data } = useRegistry();
  const [activeCat, setActiveCat] = useState<string>("signal_engine");

  const grouped = useMemo(() => {
    const g: Record<string, RegistryComponent[]> = {};
    for (const c of data?.components ?? []) (g[c.category] ??= []).push(c);
    return g;
  }, [data]);

  const cats = Object.keys(grouped).sort((a, b) => (grouped[b]?.length ?? 0) - (grouped[a]?.length ?? 0));

  return (
    <Section
      id="harita"
      title="İçeride neler var?"
      subtitle={`${data?.components.length ?? 0} parça birlikte çalışıyor. Birine dokun, ne yaptığını gör.`}
    >
      <DataFlowRibbon />
      <GlassCard>
        <div className="mb-4 flex flex-wrap gap-2">
          {cats.map((cat) => {
            const active = activeCat === cat;
            const color = CAT_COLORS[cat] ?? "#D6C6CF";
            return (
              <button
                key={cat}
                onClick={() => setActiveCat(cat)}
                className={cx("flex items-center gap-1.5 min-h-[44px] rounded-full px-4 text-[15px] font-medium transition", active ? "text-ink" : "bg-raised text-ink-2 hover:text-ink")}
                style={active ? { background: `${color}22` } : undefined}
              >
                <span style={{ color: active ? color : undefined }}>{CAT_ICONS[cat]}</span>
                {catLabel(cat)}
                <span className="opacity-60">{grouped[cat].length}</span>
              </button>
            );
          })}
        </div>
        {cats.length === 0 && <EmptyState text="Liste geliyor" />}
        <div className="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-3">
          {(grouped[activeCat] ?? []).map((c, i) => (
            <ComponentCard key={c.id} comp={c} index={i} />
          ))}
        </div>
      </GlassCard>
    </Section>
  );
}
