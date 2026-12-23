"use client";

/**
 * Neural panel i18n — rides the app-wide I18nProvider (root providers.tsx)
 * so the panel follows the same language selection as the rest of the app.
 * `L(tr, en)` picks by the provider locale; `LangToggle` flips it through
 * the provider (which also syncs the zustand store + localStorage).
 */

import { useI18n } from "@/lib/i18n";
import type { Locale } from "@/lib/i18n/store";

export type LFn = (tr: string, en: string) => string;

export function useNeuralLocale(): { locale: Locale; L: LFn } {
  const { locale } = useI18n();
  const L: LFn = (tr, en) => (locale === "tr" ? tr : en);
  return { locale: locale as Locale, L };
}

/** Kept for API compatibility — the root I18nProvider already hydrates from localStorage. */
export function useHydrateLocale() {}

export function LangToggle() {
  const { locale, setLocale } = useI18n();
  return (
    <div className="flex items-center gap-0.5 rounded-[8px] border border-white/[0.09] bg-panel p-[2px] shadow-[inset_0_1px_2px_rgba(0,0,0,0.4)]">
      {(["tr", "en"] as Locale[]).map((l) => (
        <button
          key={l}
          type="button"
          onClick={() => setLocale(l)}
          className={`!min-h-0 h-[22px] flex items-center justify-center rounded-[6px] px-2 font-mono text-[9.5px] font-semibold tracking-[0.1em] transition-all cursor-pointer ${
            locale === l
              ? "border border-white/[0.18] bg-gradient-to-b from-[#2D3240] to-[#1E222D] text-[#F0B44C] shadow-[inset_0_1px_0_rgba(255,255,255,0.2)]"
              : "text-ink-2 hover:text-ink"
          }`}
          aria-pressed={locale === l}
        >
          {l.toUpperCase()}
        </button>
      ))}
    </div>
  );
}
