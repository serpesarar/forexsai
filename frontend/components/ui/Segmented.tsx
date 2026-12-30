"use client";

import { motion } from "framer-motion";
import { useId, type ReactNode } from "react";
import { SPRING } from "@/lib/feedback/tokens";

/** Birkaç seçenekten biri. Seçili olan hem dolgu hem yazı ağırlığıyla ayrılır, yalnız renkle değil. */
export function Segmented<T extends string>({ label, options, value, onChange, className = "", labelClassName = "" }: {
  label: string;
  options: readonly { value: T; label: string; icon?: ReactNode }[];
  value: T;
  onChange: (value: T) => void;
  className?: string;
  /** Dar yerde yazıyı gizlemek için (`sr-only`); simge ve ekran okuyucu adı kalır. */
  labelClassName?: string;
}) {
  const id = useId();
  return (
    <div role="group" aria-label={label} className={`inline-flex shrink-0 rounded-full bg-well p-1 ${className}`}>
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            title={labelClassName ? o.label : undefined}
            aria-pressed={active}
            onClick={() => onChange(o.value)}
            className={`relative flex h-11 items-center gap-1.5 whitespace-nowrap rounded-full px-4 text-[15px] max-[359px]:px-3 transition-colors ${
              active ? "font-semibold text-ink" : "font-medium text-ink-2 hover:text-ink"
            }`}
          >
            {active && <motion.span layoutId={id} transition={SPRING.snappy} className="absolute inset-0 rounded-full bg-overlay" aria-hidden />}
            <span className="relative flex items-center gap-1.5">{o.icon}<span className={labelClassName}>{o.label}</span></span>
          </button>
        );
      })}
    </div>
  );
}
