"use client";

/**
 * Dersler — analiz çıktılarından damıtılıp motorlara enjekte edilen bilgiler.
 */

import { Archive, GraduationCap } from "lucide-react";
import { motion } from "framer-motion";

import { useArchiveLesson, useLessons } from "@/lib/api/evolution";
import { Badge, EmptyState, GlassCard, Section, stagger, timeAgo } from "./ui";

const TARGET_LABELS: Record<string, string> = {
  bias_debate: "Modellerin tartışması",
  claude_decider: "Claude Decider",
  panel: "Panel",
};

export default function LessonsPanel() {
  const { data } = useLessons();
  const archive = useArchiveLesson();
  const lessons = data?.lessons ?? [];

  return (
    <Section id="dersler" title="Neler öğrendi?" subtitle="Analizlerden çıkan ve modellere öğretilen dersler.">
      <GlassCard>
        {lessons.length === 0 && <EmptyState text="Henüz ders yok. Bir analiz çalıştırıp sonucunu öğretebilirsin." icon={<GraduationCap size={22} />} />}
        <div className="space-y-2.5">
          {lessons.map((l, i) => (
            <motion.div key={l.id} {...stagger(i)} layout className="group rounded-2xl bg-raised p-3.5">
              <div className="flex items-start justify-between gap-2">
                <p className="text-[15px] font-semibold text-ink">{l.title}</p>
                <button
                  onClick={() => archive.mutate({ id: l.id, status: "archived" })}
                  className="shrink-0 flex h-11 w-11 items-center justify-center rounded-full text-ink-2 transition "
                  aria-label={`Geri çek: ${l.title}`}
                >
                  <Archive size={20} />
                </button>
              </div>
              <p className="mt-1.5 whitespace-pre-wrap text-[15px] leading-relaxed text-ink-2">{l.summary}</p>
              <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                {l.targets.map((t) => (
                  <Badge key={t} tone="purple">
                    {TARGET_LABELS[t] ?? t}
                  </Badge>
                ))}
                {l.symbol && <Badge tone="blue">{l.symbol}</Badge>}
                <span className="text-[14px] text-ink-2">{timeAgo(l.created_at)}</span>
              </div>
            </motion.div>
          ))}
        </div>
      </GlassCard>
    </Section>
  );
}
