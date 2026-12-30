"use client";

/**
 * Neural panel i18n — rides the app-wide I18nProvider (root providers.tsx)
 * so the panel follows the same language selection as the rest of the app.
 *`L(tr, en)` picks by the provider locale; the account menu changes it.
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
