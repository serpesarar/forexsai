"use client";

import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import { useNeuralLocale } from "@/components/neural/i18n";
import { formatPercent } from "@/lib/market/names";

/** Günlük değişim: ok yönü ve yazı birlikte söyler, renk yalnız destekler. */
export function Change({ value, className = "" }: { value: number; className?: string }) {
  const { locale, L } = useNeuralLocale();
  const up = value >= 0;
  const Icon = up ? ArrowUpRight : ArrowDownRight;
  return (
    <span className={`inline-flex items-center gap-0.5 font-semibold tabular-nums ${up ? "text-up" : "text-down"} ${className}`}>
      <Icon size="1.1em" aria-hidden />
      <span className="sr-only">{up ? L("yukarı", "up") : L("aşağı", "down")} </span>
      {formatPercent(value, locale === "tr")}
    </span>
  );
}
