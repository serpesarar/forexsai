"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { Mascot } from "@/components/feedback/Mascot";
import { useNeuralLocale } from "@/components/neural/i18n";
import { useUser } from "@/lib/auth/store";
import { useGrayRhino, waitText } from "@/lib/market/grayRhino";
import { formatPercent, marketName } from "@/lib/market/names";
import { sessionStates } from "@/lib/market/sessions";
import type { HomeQuote } from "./useHomeMarkets";

function hello(hour: number, L: (tr: string, en: string) => string) {
  if (hour < 5) return L("Geç saate kaldın", "Up late");
  if (hour < 12) return L("Günaydın", "Good morning");
  if (hour < 18) return L("İyi günler", "Good afternoon");
  return L("İyi akşamlar", "Good evening");
}

/** Günün özeti: ne oldu, borsa açık mı, yaklaşan önemli veri var mı. Yalnız olanı söyler; ne yapılacağını söylemez. */
export function Greeting({ symbol, quote, compact = false, children }: { symbol: string; quote?: HomeQuote; compact?: boolean; children?: ReactNode }) {
  const { locale, L } = useNeuralLocale();
  const tr = locale === "tr";
  const user = useUser();
  const rhino = useGrayRhino(tr);
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => {
    setNow(new Date());
    const timer = setInterval(() => setNow(new Date()), 30_000);
    return () => clearInterval(timer);
  }, []);
  if (!now) return <div className={compact ? "hidden w-[236px] shrink-0 xl:block" : "h-[76px]"} />;

  const name = user?.full_name?.trim().split(/\s+/)[0];
  const ny = sessionStates(now).find((s) => s.id === "NY");
  const pct = quote?.change_pct;
  const market = marketName(symbol, tr);
  const move =
    pct === undefined ? null
    : Math.abs(pct) < 0.05 ? L(`${market} bugün neredeyse yerinde.`, `${market} is almost flat today.`)
    : L(`${market} bugün ${formatPercent(pct, true)} ${pct > 0 ? "yukarıda" : "aşağıda"}.`, `${market} is ${pct > 0 ? "up" : "down"} ${formatPercent(pct, false)} today.`);
  const session = ny && (ny.open
    ? L(`New York borsası açık, kapanışa ${waitText(+ny.closesAt - +now, true)} var.`, `New York is open and closes in ${waitText(+ny.closesAt - +now, false)}.`)
    : L(`New York borsası kapalı, açılışa ${waitText(+ny.opensAt - +now, true)} var.`, `New York is closed and opens in ${waitText(+ny.opensAt - +now, false)}.`));

  const mood = rhino ? "curious" : ny?.open ? "idle" : "sleepy";
  const event = rhino && (
    <Link href="/calendar" className="block rounded-lg underline-offset-4 hover:underline">
      <span lang="en" className="block truncate font-semibold text-warn">{rhino.title}</span>
      <span className="whitespace-nowrap text-ink">{rhino.left}</span>
    </Link>
  );

  if (compact) {
    return (
      <div className="flex shrink-0 items-center gap-3 max-xl:sr-only xl:w-[236px]">
        <Mascot mood={mood} size={56} label={L("Sai'ye dokun", "Tap Sai")} />
        <div className="min-w-0">
          <h1 className="truncate font-display !text-[19px] font-bold leading-tight">{hello(now.getHours(), L)}{name ? `, ${name}` : ""}</h1>
          {event ? <div className="mt-1 text-[14px] leading-snug">{event}</div> : ny && (
            <p className="mt-1 text-[14px] leading-snug text-ink-2">
              {ny.open ? L("New York açık, kapanışa", "New York closes in") : L("New York kapalı, açılışa", "New York opens in")}{" "}
              <span className="whitespace-nowrap font-semibold text-ink">{waitText(ny.open ? +ny.closesAt - +now : +ny.opensAt - +now, tr)}</span>
            </p>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="flex items-center gap-4">
      <Mascot mood={mood} size={60} label={L("Sai'ye dokun", "Tap Sai")} />
      <div className="min-w-0 flex-1">
        <h1 className="font-display !text-2xl font-bold leading-tight text-ink">
          {hello(now.getHours(), L)}{name ? `, ${name}` : ""}
        </h1>
        <p className="mt-0.5 text-[15px] leading-snug text-ink-2">{[move, session].filter(Boolean).join(" ")}</p>
        {event && <div className="mt-1.5 text-[15px] leading-snug">{event}</div>}
      </div>
      {children}
    </div>
  );
}
