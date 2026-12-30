"use client";

import { useI18nStore, type Locale } from "@/lib/i18n/store";

const LANGUAGES: { code: Locale; label: string }[] = [
  { code: "tr", label: "Türkçe" },
  { code: "en", label: "English" },
];

export function LanguageSwitcher() {
  const { locale, setLocale } = useI18nStore();
  return (
    <div className="inline-flex rounded-full bg-raised p-1">
      {LANGUAGES.map(({ code, label }) => (
        <button
          key={code}
          type="button"
          lang={code}
          onClick={() => setLocale(code)}
          aria-pressed={locale === code}
          className={`h-10 rounded-full px-3.5 text-[14px] font-medium transition-colors ${locale === code ? "bg-ink text-canvas" : "text-ink-2 hover:text-ink"}`}
        >
          {label}
        </button>
      ))}
    </div>
  );
}
