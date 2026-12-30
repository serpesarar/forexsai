"use client";

import type { ReactNode } from "react";
import type { ProposalStatus, Severity } from "@/lib/api/aiOps";

export const SMALL = "inline-flex min-h-[44px] items-center justify-center gap-2 rounded-full bg-raised px-5 text-[15px] font-semibold text-ink transition-colors hover:bg-overlay disabled:opacity-50";

export const SEVERITY: Record<Severity | "none", { label: string; tone: string }> = {
  critical: { label: "Acil", tone: "bg-down/15 text-down" },
  high: { label: "Önemli", tone: "bg-warn/15 text-warn" },
  medium: { label: "Orta", tone: "bg-info/15 text-info" },
  low: { label: "Küçük", tone: "bg-overlay text-ink-2" },
  none: { label: "Değişiklik gerekmiyor", tone: "bg-overlay text-ink-2" },
};

export const STATUS: Record<ProposalStatus | "applied", string> = {
  pending: "Bekliyor", reviewed: "İncelendi", approved: "Onaylandı", rejected: "Reddedildi",
  implemented: "Uygulandı", applied: "Uygulandı", rolled_back: "Geri alındı",
};

export const SYMBOLS: Record<string, string> = {
  XAUUSD: "Altın", "NDX.INDX": "Nasdaq", "GDAXI.INDX": "DAX", "USOIL.FOREX": "Petrol",
};
export const symbolName = (s: string) => SYMBOLS[s] ?? s;

export const num = (n: number | null | undefined, digits = 0) =>
  n == null ? "—" : n.toLocaleString("tr-TR", { maximumFractionDigits: digits });
export const signed = (n: number | null | undefined, digits = 0) =>
  n == null ? "—" : `${n > 0 ? "+" : ""}${num(n, digits)}`;
export const goodBad = (n: number | null | undefined) => (!n ? "text-ink" : n > 0 ? "text-up" : "text-down");
export const when = (iso: string) => new Date(iso).toLocaleString("tr-TR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
export const errorText = (e: unknown) => (e instanceof Error ? e.message : "bilinmeyen hata");

export function Tag({ tone, children }: { tone: string; children: ReactNode }) {
  return <span className={`inline-flex shrink-0 rounded-full px-3 py-1 text-[14px] font-medium ${tone}`}>{children}</span>;
}

export function Figure({ label, value, note, tone = "text-ink" }: { label: string; value: string; note?: string; tone?: string }) {
  return (
    <div className="min-w-0">
      <p className="text-[14px] text-ink-2">{label}</p>
      <p className={`font-display text-[22px] font-bold ${tone}`}>{value}</p>
      {note && <p className="text-[14px] leading-5 text-ink-2">{note}</p>}
    </div>
  );
}

export function Figures({ children }: { children: ReactNode }) {
  return <div className="grid grid-cols-2 gap-x-4 gap-y-5 md:grid-cols-4">{children}</div>;
}

export function More({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details>
      <summary className="flex min-h-[44px] cursor-pointer items-center text-[15px] font-medium text-info">{title}</summary>
      <div className="pb-2 pt-1">{children}</div>
    </details>
  );
}
