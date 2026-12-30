"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowDown, Pause, Play } from "lucide-react";
import { TypeAnimation } from "react-type-animation";
import { useI18n } from "@/lib/i18n";
import { CORE_MARKETS } from "@/lib/api/market";
import { useSiteCopy } from "@/lib/site";
import { useSitePrices } from "@/components/site/useSitePrices";
import { LetterCascade, Magnetic } from "./fx";
import css from "./landing.module.css";
import type { Reading } from "./market3d";
import { MarketScene } from "./MarketScene";

const LETTER = "text-[15.5vw] sm:text-[104px] lg:text-[136px] leading-none tracking-[0.06em]";
const CHIP = "absolute z-20 hidden rounded-full border border-line/20 bg-canvas/80 px-4 py-2.5 text-[15px] text-ink-2 lg:block";

export function GlowLink({ href, children }: { href: string; children: string }) {
  return (
    <Magnetic>
      <Link href={href} className={`${css.conic} inline-block rounded-full`}>
        <span className="flex h-[54px] items-center justify-center rounded-full bg-[#0a2531] px-9 text-[18px] font-semibold text-ink transition-colors hover:bg-[#0f3947]">{children}</span>
      </Link>
    </Magnetic>
  );
}

export function LandingHero({ still, onToggle }: { still: boolean; onToggle: () => void }) {
  const { home, landing } = useSiteCopy();
  const { locale } = useI18n();
  const [reading, setReading] = useState<Reading | null>(null);
  const c = landing.chips;
  // Rozetler sahnedeki örnek mumları gerçekten okur, sabit yazı değildir
  const chips = reading && [
    { at: "left-[5%] top-[25%]", label: c.trend, value: c[reading.trend], tone: { up: "text-up", down: "text-down", flat: "text-ink" }[reading.trend] },
    { at: "right-[5%] top-[23%]", label: c.last, value: reading.up ? c.up : c.down, tone: reading.up ? "text-up" : "text-down" },
    { at: "right-[8%] top-[42%]", label: c.mood, value: reading.calm ? c.calm : c.rough, tone: "text-brand" },
  ];

  return (
    <section className="relative -mt-[72px] h-[calc(100svh-env(safe-area-inset-top)-env(safe-area-inset-bottom))] min-h-[640px] cursor-pointer overflow-hidden">
      <MarketScene still={still} labels={landing.level} onReading={setReading} />
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_60%_38%_at_50%_36%,rgba(4,6,12,0.88),transparent)]" />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-28 bg-gradient-to-b from-transparent to-canvas" />

      {chips?.map(({ at, label, value, tone }, i) => (
        <p key={label} aria-hidden className={`${CHIP} ${at} ${css.float}`} style={{ animationDelay: `${i * -1.7}s` }}>
          {label} <strong className={`ml-1 font-semibold ${tone}`}>{value}</strong>
        </p>
      ))}

      <div className="relative z-10 flex flex-col items-center px-5 pt-[17svh] text-center">
        <p className="mb-5 text-[16px] font-medium text-brand">{landing.pill}</p>
        <h1 className="!m-0 whitespace-nowrap !leading-none" aria-label="ForexSAI">
          <LetterCascade text="FOREX" delay={0.2} className={`${LETTER} font-bold`} letterClassName="bg-gradient-to-b from-white via-gray-200 to-[#8d9ab5] bg-clip-text text-transparent" />
          <LetterCascade text="SAI" delay={0.6} className={`${LETTER} ml-[0.12em] font-light`} letterClassName="bg-gradient-to-b from-[#a5f3fc] to-[#06b6d4] bg-clip-text text-transparent" />
        </h1>
        <p className="sr-only">{home.title}. {home.lead}</p>
        <div className="mt-5 h-9 text-[20px] text-ink md:text-[24px]" aria-hidden>
          {still ? landing.lines[0] : (
            <TypeAnimation key={locale} sequence={landing.lines.flatMap((line) => [line, 2600])} speed={55} deletionSpeed={80} repeat={Infinity} cursor />
          )}
        </div>
        <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row sm:gap-4">
          <GlowLink href="/signup">{home.primary}</GlowLink>
          <Link href="/demo" className="flex h-[54px] items-center rounded-full border border-line/25 bg-canvas/85 px-7 text-[17px] font-semibold text-ink transition-colors hover:border-brand">{home.secondary}</Link>
        </div>
      </div>

      <div className="absolute inset-x-0 bottom-3 z-20 mx-auto flex max-w-6xl items-center justify-between gap-3 px-5 text-[14px] text-ink-2 md:px-8">
        <button type="button" onClick={(e) => { e.stopPropagation(); onToggle(); }} aria-label={still ? landing.play : landing.pause} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-line/25 bg-canvas/80 text-ink hover:border-brand">
          {still ? <Play size={17} aria-hidden /> : <Pause size={17} aria-hidden />}
        </button>
        <p className="text-center">{landing.sample}</p>
        <a href="#motor" aria-label={landing.scroll} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-line/25 bg-canvas/80 text-ink hover:border-brand">
          <ArrowDown size={18} aria-hidden />
        </a>
      </div>
    </section>
  );
}

/** Akan fiyat bandı. Sayılar gerçek; besleme yoksa bant hiç çıkmaz. */
export function PriceTape() {
  const { locale } = useI18n();
  const { home } = useSiteCopy();
  const { data } = useSitePrices();
  const rows = CORE_MARKETS.filter(({ code }) => data?.[code]);
  if (!data || !rows.length) return null;
  const items = rows.map(({ code, name }) => ({
    name: name[locale === "tr" ? 0 : 1],
    price: data[code].toLocaleString(locale === "tr" ? "tr-TR" : "en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
  }));

  return (
    <section aria-label={home.pricesLabel} className="relative overflow-hidden border-y border-line/15 bg-well/80 py-5">
      <ul className="sr-only">{items.map(({ name, price }) => <li key={name}>{name} {price}</li>)}</ul>
      <div className={`flex w-max ${css.tape}`} aria-hidden>
        {Array.from({ length: 8 }, (_, copy) => items.map(({ name, price }) => (
          <span key={`${copy}-${name}`} className="flex items-center gap-3 pr-10 text-[17px]">
            <span className="h-2 w-2 rotate-45 bg-brand" />
            <span className="text-ink-2">{name}</span>
            <span className="font-semibold tabular-nums text-ink">{price}</span>
          </span>
        )))}
      </div>
    </section>
  );
}
