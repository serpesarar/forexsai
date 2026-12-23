"use client";

/** Alt sayfaların ortak iskeleti: başlık, içerik, yükleniyor / veri yok durumları. */
import type { LucideIcon } from "lucide-react";
import { motion } from "framer-motion";
import { useId, type ReactNode } from "react";
import { Mascot } from "@/components/feedback/Mascot";
import { SPRING, type MascotMood } from "@/lib/feedback/tokens";

export function PageShell({ icon: Icon, title, subtitle, actions, children }: {
  icon: LucideIcon; title: string; subtitle: string; actions?: ReactNode; children: ReactNode;
}) {
  return (
    <div className="min-h-screen bg-canvas p-4 text-ink md:p-6">
      <div className="mx-auto max-w-6xl">
        <header className="mb-6 flex flex-col gap-4 md:mb-8 md:flex-row md:items-end md:justify-between">
          <div>
            <h1 className="flex items-center gap-3 text-2xl font-bold">
              <Icon className="h-6 w-6 text-ink-3" aria-hidden />
              {title}
            </h1>
            <p className="mt-1 text-sm text-ink-2">{subtitle}</p>
          </div>
          {actions}
        </header>
        {children}
      </div>
    </div>
  );
}

export function Panel({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-xl border border-white/[0.08] bg-panel ${className}`}>{children}</div>;
}

/** mood: veri yoksa "sleepy", kaynağa ulaşılamıyorsa "worried" */
export function StateMessage({ children, action, mood = "sleepy" }: { children: ReactNode; action?: ReactNode; mood?: MascotMood }) {
  return (
    <Panel className="px-6 py-12 text-center text-sm text-ink-2">
      <Mascot mood={mood} size={64} className="mb-3" />
      <p>{children}</p>
      {action && <div className="mt-4">{action}</div>}
    </Panel>
  );
}

export function LoadingRows({ rows = 5 }: { rows?: number }) {
  return (
    <div className="space-y-2" role="status" aria-label="…">
      {Array.from({ length: rows }, (_, i) => <div key={i} className="h-14 animate-pulse rounded-xl bg-panel" />)}
    </div>
  );
}

export function Stat({ label, value, tone = "text-ink" }: { label: string; value: string; tone?: string }) {
  return (
    <Panel className="p-4">
      <p className="text-sm text-ink-3">{label}</p>
      <p className={`mt-1 text-2xl font-bold ${tone}`}>{value}</p>
    </Panel>
  );
}

export function Pills<T extends string | number>({ options, value, onChange }: {
  options: { value: T; label: string }[]; value: T; onChange: (v: T) => void;
}) {
  const id = useId();
  return (
    <div className="flex flex-wrap gap-1 rounded-lg bg-panel p-1">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={value === o.value}
          onClick={() => onChange(o.value)}
          className={`relative min-h-[40px] rounded-md px-4 text-sm font-medium transition-colors ${value === o.value ? "text-ink" : "text-ink-3 hover:text-ink"}`}
        >
          {value === o.value && <motion.span layoutId={id} transition={SPRING.snappy} className="absolute inset-0 rounded-md bg-raised" aria-hidden />}
          <span className="relative">{o.label}</span>
        </button>
      ))}
    </div>
  );
}

export const TH = "p-4 text-xs font-medium text-ink-3";
