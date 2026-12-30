"use client";

import { Check } from "lucide-react";
import Link from "next/link";
import { useNeuralLocale } from "@/components/neural/i18n";
import { PageShell, Panel, SECONDARY } from "@/components/ui/PageShell";
import { useI18nStore, type Locale } from "@/lib/i18n/store";

const LANGUAGES: { id: Locale; name: string; sample: string }[] = [
  { id: "tr", name: "Türkçe", sample: "Bugün piyasada neler oluyor?" },
  { id: "en", name: "English", sample: "What's happening in the market today?" },
];

export default function AppearancePage() {
  const { L, locale } = useNeuralLocale();
  const setLocale = useI18nStore((s) => s.setLocale);
  return (
    <PageShell narrow back={{ href: "/account", label: L("Hesabın", "Your account") }} title={L("Hangi dilde konuşalım?", "Which language shall we use?")}>
      <div role="radiogroup" aria-label={L("Dil", "Language")} className="grid gap-4 sm:grid-cols-2">
        {LANGUAGES.map((lang) => {
          const active = locale === lang.id;
          return (
            <button key={lang.id} type="button" role="radio" aria-checked={active} lang={lang.id} onClick={() => setLocale(lang.id)}
              className={`flex min-h-[120px] items-start justify-between gap-3 rounded-3xl p-6 text-left ${active ? "bg-ink text-canvas" : "bg-panel hover:bg-raised"}`}>
              <span><span className="block font-display text-[24px] font-bold">{lang.name}</span><span className="mt-1 block text-[16px]">{lang.sample}</span></span>
              {active && <Check size={24} aria-hidden />}
            </button>
          );
        })}
      </div>
      <Panel title={L("Hareket gözünü mü yoruyor?", "Is the motion too much?")} note={L("Animasyonları azaltabilir, sesleri ve Fitil'i kapatabilirsin. Grafiğin açık renkli hâli grafik stüdyosunda.", "You can reduce animations and turn off sounds or Fitil. The light chart lives in the chart studio.")} className="mt-5">
        <div className="p-6 pt-4"><Link href="/account/feedback" className={SECONDARY}>{L("Ses ve hareket ayarları", "Sound and motion settings")}</Link></div>
      </Panel>
    </PageShell>
  );
}
