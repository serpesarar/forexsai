"use client";

/** Alt sayfaların ortak iskeleti: başlık, içerik, yükleniyor / veri yok durumları. */
import { ChevronDown, ChevronLeft } from "lucide-react";
import Link from "next/link";
import { motion } from "framer-motion";
import { useCallback, useEffect, useId, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Mascot } from "@/components/feedback/Mascot";
import { SPRING, type MascotMood } from "@/lib/feedback/tokens";

export function PageShell({ title, subtitle, actions, back, narrow = false, children }: {
  title: string; subtitle?: string; actions?: ReactNode; back?: { href: string; label: string }; narrow?: boolean; children: ReactNode;
}) {
  return (
    <div className="min-h-screen bg-canvas px-4 pb-20 pt-8 text-ink md:px-8 md:pt-12">
      <div className={`mx-auto ${narrow ? "max-w-3xl" : "max-w-7xl"}`}>
        {back && (
          <Link href={back.href} className="-ml-2 mb-3 inline-flex h-11 items-center gap-1 rounded-full px-3 text-[15px] text-ink-2 hover:text-ink">
            <ChevronLeft size={18} aria-hidden /> {back.label}
          </Link>
        )}
        <header className="mb-7 flex flex-col gap-5 md:mb-9 md:flex-row md:items-end md:justify-between">
          <div>
            <h1 className="text-balance font-display !text-[34px] !font-bold !leading-[1.08] md:!text-[46px]">{title}</h1>
            {subtitle && <p className="mt-2 max-w-2xl text-[17px] leading-7 text-ink-2">{subtitle}</p>}
          </div>
          {actions && <div className="md:max-w-[60%] md:shrink-0">{actions}</div>}
        </header>
        {children}
      </div>
    </div>
  );
}

export function Panel({ title, note, children, className = "" }: { title?: string; note?: string; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-3xl bg-panel ${className}`}>
      {title && (
        <div className="px-6 pb-1 pt-6">
          <h2 className="font-display !text-[22px] !font-bold">{title}</h2>
          {note && <p className="mt-1 text-[15px] leading-6 text-ink-2">{note}</p>}
        </div>
      )}
      {children}
    </section>
  );
}

/** Merak edene ayrıntı: kapalı başlar, sayfayı kalabalıklaştırmaz. */
export function Details({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="group rounded-3xl bg-panel">
      <summary className="flex min-h-[60px] cursor-pointer list-none items-center justify-between gap-3 rounded-3xl px-6 text-[17px] font-medium [&::-webkit-details-marker]:hidden">
        {title}
        <ChevronDown size={20} className="shrink-0 text-ink-2 transition-transform group-open:rotate-180" aria-hidden />
      </summary>
      <div className="px-6 pb-6">{children}</div>
    </details>
  );
}

/** mood: veri yoksa "sleepy", kaynağa ulaşılamıyorsa "worried" */
export function StateMessage({ children, action, mood = "sleepy" }: { children: ReactNode; action?: ReactNode; mood?: MascotMood }) {
  return (
    <div className="rounded-3xl bg-panel px-6 py-12 text-center text-[17px] leading-7 text-ink-2" role="status">
      <Mascot mood={mood} size={84} className="mb-3" />
      <div className="mx-auto max-w-lg text-balance">{children}</div>
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  );
}

export function LoadingRows({ rows = 5 }: { rows?: number }) {
  return (
    <div className="space-y-3" role="status" aria-label="…">
      {Array.from({ length: rows }, (_, i) => <div key={i} className="h-16 animate-pulse rounded-2xl bg-panel" />)}
    </div>
  );
}

export function Stat({ label, value, tone = "text-ink" }: { label: string; value: string; tone?: string }) {
  return (
    <div className="rounded-3xl bg-panel px-6 py-5">
      <p className="text-[15px] text-ink-2">{label}</p>
      <p className={`mt-1 font-display text-[28px] font-bold leading-tight ${tone}`}>{value}</p>
    </div>
  );
}

/** Telefonda tek sıra kalır ve yana kaydırılır; seçili olan hep görünür, devamı olan kenar solar. Geniş ekranda alt satıra iner. */
export function Pills<T extends string | number>({ label, options, value, onChange }: {
  label?: string; options: readonly { value: T; label: string; hint?: string }[]; value: T; onChange: (v: T) => void;
}) {
  const id = useId();
  const row = useRef<HTMLDivElement>(null);
  const [edges, setEdges] = useState({ left: false, right: false });
  const measure = useCallback(() => {
    const el = row.current;
    if (!el) return;
    const left = el.scrollLeft > 4;
    const right = el.scrollLeft + el.clientWidth < el.scrollWidth - 4;
    setEdges((prev) => (prev.left === left && prev.right === right ? prev : { left, right }));
  }, []);

  useEffect(() => {
    const el = row.current;
    const picked = el?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (el && picked) el.scrollLeft = picked.offsetLeft - (el.clientWidth - picked.offsetWidth) / 2;
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, [value, options.length, measure]);

  return (
    <motion.div
      ref={row} layoutScroll role="group" aria-label={label} onScroll={measure}
      style={{ "--fade-l": edges.left ? "36px" : "0px", "--fade-r": edges.right ? "36px" : "0px" } as CSSProperties}
      className="mobile-scroll-x relative flex w-fit max-w-full gap-1 overflow-x-auto overscroll-x-contain rounded-full bg-well p-1 max-sm:[mask-image:linear-gradient(to_right,transparent,#000_var(--fade-l),#000_calc(100%-var(--fade-r)),transparent)] sm:flex-wrap sm:rounded-3xl"
    >
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          title={o.hint}
          aria-pressed={value === o.value}
          onClick={() => onChange(o.value)}
          className={`relative min-h-[40px] shrink-0 whitespace-nowrap rounded-full max-sm:min-h-[44px] px-4 text-[15px] transition-colors ${value === o.value ? "font-semibold text-ink" : "font-medium text-ink-2 hover:text-ink"}`}
        >
          {value === o.value && <motion.span layoutId={id} transition={SPRING.snappy} className="absolute inset-0 rounded-full bg-overlay" aria-hidden />}
          <span className="relative">{o.label}</span>
        </button>
      ))}
    </motion.div>
  );
}

/** Üstünde adı yazan seçim satırı. */
export function Choice<T extends string | number>(props: { label: string; options: readonly { value: T; label: string }[]; value: T; onChange: (v: T) => void }) {
  return (
    <div>
      <p className="mb-1.5 text-[15px] text-ink-2" aria-hidden>{props.label}</p>
      <Pills {...props} />
    </div>
  );
}

export const TH = "px-6 py-3 text-[14px] font-medium text-ink-2";
export const PRIMARY = "inline-flex min-h-[48px] items-center justify-center gap-2 rounded-full bg-brand px-6 text-[16px] font-semibold text-canvas transition-colors hover:bg-brand/90 disabled:opacity-50";
export const SECONDARY = "inline-flex min-h-[48px] items-center justify-center gap-2 rounded-full bg-raised px-6 text-[16px] font-semibold text-ink transition-colors hover:bg-overlay disabled:opacity-50";
export const FIELD = "min-h-[52px] w-full rounded-2xl border border-line/[0.14] bg-well px-4 text-[16px] text-ink placeholder:text-ink-3 focus:border-brand";
