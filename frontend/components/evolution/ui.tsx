"use client";

/** Evrim sayfasının ortak parçaları; renkler site paletinden (theme.tokens.css) gelir. */

import { motion, type MotionProps } from "framer-motion";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Mascot } from "@/components/feedback/Mascot";

export function cx(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(" ");
}

/** Modeller adıyla ayrılır; çubuk rengi tek tutulur ki renk yalnız iyi/kötü anlamı taşısın. */
export function modelColor(_name: string): string {
  return "#A6C1FF";
}

export const CATEGORY_LABELS: Record<string, string> = {
  signal_engine: "Karar veren modeller",
  agent: "Yapay zekâ ajanları",
  learning: "Öğrenme ve analiz",
  gate: "Güvenlik kontrolleri",
  data: "Veri kaynakları",
  bot: "Canlı bot",
  infra: "Altyapı",
  error_analysis: "Hatalar",
  performance: "Performans",
  backtest: "Geçmişte deneme",
  pattern_mining: "Tekrar eden örüntüler",
  calibration: "Ayar ve eğitim",
  data_repair: "Veri onarımı",
  other: "Diğer",
  research: "Araştırma",
  validation: "Doğrulama",
  report: "Raporlar",
  analysis: "Analiz",
  service: "Servisler",
  infrastructure: "Altyapı",
};

export function catLabel(cat: string): string {
  return CATEGORY_LABELS[cat] ?? cat;
}

// ── Animasyon varyantları ────────────────────────────────────────────────

export const fadeUp: MotionProps = {
  initial: { opacity: 0, y: 20 },
  whileInView: { opacity: 1, y: 0 },
  viewport: { once: true, margin: "-40px" },
  transition: { duration: 0.5, ease: [0.22, 1, 0.36, 1] },
};

export const stagger = (i: number): MotionProps => ({
  initial: { opacity: 0, y: 16, scale: 0.98 },
  whileInView: { opacity: 1, y: 0, scale: 1 },
  viewport: { once: true, margin: "-30px" },
  transition: { duration: 0.45, delay: Math.min(i * 0.05, 0.4), ease: [0.22, 1, 0.36, 1] },
});

// ── Bölüm ─────────────────────────────────────────────────────────────────

export function Section({ id, title, subtitle, children }: { id: string; title: string; subtitle?: string; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-28">
      <h2 className="font-display !text-[26px] !font-bold">{title}</h2>
      {subtitle && <p className="mb-5 mt-1 max-w-2xl text-[16px] leading-7 text-ink-2">{subtitle}</p>}
      {children}
    </section>
  );
}

export function GlassCard({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={cx("min-w-0 rounded-3xl bg-panel p-5 md:p-6", className)}>{children}</div>;
}

/** Yükleme iskeleti — parıltılı placeholder (boş 'Yükleniyor…' yazısı yerine). */
export function Skeleton({ className = "" }: { className?: string }) {
  return <div aria-hidden className={cx("animate-pulse rounded-2xl bg-raised", className)} />;
}

// ── Rozet ─────────────────────────────────────────────────────────────────

const TONES: Record<string, string> = {
  slate: "bg-overlay text-ink-2",
  green: "bg-up/15 text-up",
  red: "bg-down/15 text-down",
  amber: "bg-warn/20 text-warn",
  blue: "bg-info/15 text-info",
  purple: "bg-info/15 text-info",
  teal: "bg-info/15 text-info",
};

export function Badge({
  children,
  tone = "slate",
}: {
  children: ReactNode;
  tone?: keyof typeof TONES;
}) {
  return (
    <span className={cx("inline-flex items-center gap-1 rounded-full px-3 py-1 text-[14px]", TONES[tone])}>
      {children}
    </span>
  );
}

// ── Gradyan ilerleme çubuğu ────────────────────────────────────────────────

export function ProgressBar({ pct, color, delay = 0 }: { pct: number; color: string; delay?: number }) {
  const clamped = Math.max(2, Math.min(100, pct));
  return (
    <div className="h-2.5 w-full overflow-hidden rounded-full bg-well">
      <motion.div
        initial={{ width: 0 }}
        whileInView={{ width: `${clamped}%` }}
        viewport={{ once: true }}
        transition={{ duration: 1, delay, ease: [0.22, 1, 0.36, 1] }}
        className="h-full rounded-full"
        style={{ background: color }}
      />
    </div>
  );
}

// ── Dairesel ilerleme (gauge) ──────────────────────────────────────────────

export function Ring({
  pct,
  size = 132,
  stroke = 10,
  color = "#A6C1FF",
  children,
}: {
  pct: number;
  size?: number;
  stroke?: number;
  color?: string;
  children?: ReactNode;
}) {
  const r = (size - stroke) / 2;
  const circ = 2 * Math.PI * r;
  const clamped = Math.max(0, Math.min(100, pct));
  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgb(var(--fx-well))" strokeWidth={stroke} />
        <motion.circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={color}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circ}
          initial={{ strokeDashoffset: circ }}
          whileInView={{ strokeDashoffset: circ - (circ * clamped) / 100 }}
          viewport={{ once: true }}
          transition={{ duration: 1.2, ease: [0.22, 1, 0.36, 1] }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">{children}</div>
    </div>
  );
}

// ── Sayaç animasyonu ───────────────────────────────────────────────────────

export function AnimatedNumber({ value, className = "" }: { value: number; className?: string }) {
  const [display, setDisplay] = useState(0);
  const fromRef = useRef(0);

  useEffect(() => {
    const from = fromRef.current;
    const to = value;
    if (from === to) return;
    const dur = 900;
    let raf = 0;
    let start: number | null = null;
    const tick = (t: number) => {
      if (start === null) start = t;
      const p = Math.min(1, (t - start) / dur);
      const eased = 1 - Math.pow(1 - p, 3); // easeOutCubic
      const cur = Math.round(from + (to - from) * eased);
      setDisplay(cur);
      fromRef.current = cur;
      if (p < 1) raf = requestAnimationFrame(tick);
      else fromRef.current = to;
    };
    raf = requestAnimationFrame(tick);
    // Emniyet: rAF kısıtlanırsa (arka plan sekme / bazı gömülü tarayıcılar)
    // süre sonunda kesin değeri göster — sayı asla yanlış kalmasın.
    const safety = setTimeout(() => {
      setDisplay(to);
      fromRef.current = to;
    }, dur + 120);
    return () => {
      cancelAnimationFrame(raf);
      clearTimeout(safety);
    };
  }, [value]);

  return <span className={className}>{display.toLocaleString("tr-TR")}</span>;
}

// ── Canlı nabız ─────────────────────────────────────────────────────────────

export function PulseDot({ color = "#7FDCA6" }: { color?: string }) {
  return (
    <span className="relative flex h-2.5 w-2.5">
      <span className="absolute inline-flex h-full w-full animate-ping rounded-full opacity-70" style={{ backgroundColor: color }} />
      <span className="relative inline-flex h-2.5 w-2.5 rounded-full" style={{ backgroundColor: color }} />
    </span>
  );
}

export function EmptyState({ text }: { text: string; icon?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3 py-10 text-center text-[16px] text-ink-2">
      <Mascot mood="sleepy" size={64} />
      {text}
    </div>
  );
}

export function timeAgo(iso: string): string {
  if (!iso) return "";
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return "";
  const mins = Math.round((Date.now() - then) / 60_000);
  if (mins < 1) return "az önce";
  if (mins < 60) return `${mins} dk önce`;
  const hours = Math.round(mins / 60);
  if (hours < 48) return `${hours} sa önce`;
  return `${Math.round(hours / 24)} gün önce`;
}
