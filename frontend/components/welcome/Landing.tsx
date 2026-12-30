"use client";

/**
 * Ana sayfa: "Piyasayı izleyen makine". Eski gece tasarımının geliştirilmiş hâli.
 * Tek bir düğme bütün hareketi durdurur; sistemde hareketi kapatanlar zaten durmuş görür.
 */

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import { Check, X } from "lucide-react";
import { Mascot } from "@/components/feedback/Mascot";
import { useDocumentTitle } from "@/components/site/SitePage";
import { ToolSketch } from "@/components/site/ToolSketch";
import { useI18n } from "@/lib/i18n";
import { useSiteCopy } from "@/lib/site";
import { useCalmMotion } from "@/lib/useCalmMotion";
import { SAI_STORY } from "@/lib/site/saiStory";
import { CountUp, ScrollProgressBar, TiltCard, WordReveal } from "./fx";
import css from "./landing.module.css";
import { GlowLink, LandingHero, PriceTape } from "./LandingHero";
import { ModelEngine } from "./ModelEngine";
import { SampleSignal } from "./SampleSignal";
import { Starfield } from "./Starfield";

const EASE = [0.22, 1, 0.36, 1] as const;
const WRAP = "relative mx-auto max-w-6xl px-5 md:px-8";

/** Eskisi gibi iki satır: ilki parlak ve kalın, ikincisi ince ve sönük. */
function Title({ lines, center = false }: { lines: string[]; center?: boolean }) {
  return (
    <h2 className={`font-display !text-[40px] !leading-[1.08] md:!text-[64px] ${center ? "text-center" : ""}`}>
      <WordReveal text={lines[0]} wordClassName="font-bold bg-gradient-to-br from-white via-gray-200 to-[#8d9ab5] bg-clip-text text-transparent" />
      <br />
      <WordReveal text={lines[1]} delay={0.2} wordClassName="font-normal text-ink-3" />
    </h2>
  );
}

function Rise({ children, delay = 0, className = "" }: { children: ReactNode; delay?: number; className?: string }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 44 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "10000px 0px -60px 0px" }}
      transition={{ duration: 0.8, delay, ease: EASE }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function Landing() {
  const { auth, home, landing, pricing } = useSiteCopy();
  const { locale } = useI18n();
  const reduced = useCalmMotion();
  const [choice, setChoice] = useState<boolean | null>(null);
  const still = choice ?? reduced;
  useDocumentTitle(home.title);

  return (
    <div className={`overflow-x-clip ${still ? css.still : ""}`}>
      <Starfield still={still} />
      <ScrollProgressBar />
      <LandingHero still={still} onToggle={() => setChoice(!still)} />
      <PriceTape />

      <section id="motor" className={`${WRAP} scroll-mt-16 py-24 md:py-36`}>
        <Title lines={landing.engineTitle} />
        <Rise>
          <p className="mb-14 mt-6 max-w-2xl text-[18px] leading-8 text-ink-2">{landing.engineLead}</p>
        </Rise>
        <Rise><ModelEngine still={still} /></Rise>
      </section>

      <section className="relative border-y border-line/15 bg-well/60 py-14 md:py-20">
        <dl className={`${WRAP} grid grid-cols-2 gap-x-6 gap-y-10 md:grid-cols-4`}>
          {landing.stats.map(({ to, suffix, label }) => (
            <div key={label} className="flex flex-col-reverse justify-end">
              <dt className="mt-2 text-[16px] leading-6 text-ink-2">{label}</dt>
              <dd className="font-display text-[52px] font-bold leading-none tabular-nums text-ink md:text-[64px]"><CountUp to={to} suffix={suffix} /></dd>
            </div>
          ))}
        </dl>
      </section>

      <section className={`${WRAP} grid grid-cols-1 items-center gap-12 pt-24 md:pt-36 lg:grid-cols-2 lg:gap-20`}>
        <Rise className="relative flex justify-center">
          <span lang="ja" aria-hidden className="pointer-events-none absolute inset-0 flex select-none items-center justify-center text-[300px] font-bold leading-none text-brand/[0.09] md:text-[440px]">犀</span>
          <Mascot size={300} label={auth.mascot} className="relative max-sm:my-6 max-sm:scale-[0.8]" />
        </Rise>
        <div>
          <Title lines={landing.nameTitle} />
          <Rise>
            <p className="mt-6 text-[18px] leading-8 text-ink-2">{landing.nameLead}</p>
            <dl className="mt-8 space-y-5">
              {landing.nameTraits.map(({ title, text }) => (
                <div key={title} className="border-l-2 border-brand/60 pl-5">
                  <dt className="text-[18px] font-semibold text-ink">{title}</dt>
                  <dd className="mt-1 text-[17px] leading-7 text-ink-2">{text}</dd>
                </div>
              ))}
            </dl>
            <Link href="/sai" className="mt-6 inline-flex min-h-11 items-center text-[17px] font-semibold text-brand underline-offset-4 hover:underline">{SAI_STORY[locale === "tr" ? "tr" : "en"].more}</Link>
          </Rise>
        </div>
      </section>

      <section className={`${WRAP} grid items-center gap-14 py-24 md:py-36 lg:grid-cols-2 lg:gap-20`}>
        <div>
          <Title lines={landing.signalTitle} />
          <Rise>
            <p className="mt-6 text-[18px] leading-8 text-ink-2">{landing.signalLead}</p>
            <ul className="mt-8 space-y-4">
              {landing.signalPoints.map((text) => (
                <li key={text} className="flex gap-4 text-[17px] leading-7 text-ink">
                  <span className="mt-2.5 h-2 w-2 shrink-0 rotate-45 bg-brand" aria-hidden />
                  {text}
                </li>
              ))}
            </ul>
          </Rise>
        </div>
        <Rise><SampleSignal still={still} /></Rise>
      </section>

      <section className={`${WRAP} pb-24 md:pb-36`}>
        <Title lines={landing.toolsTitle} />
        <div className="mt-12 grid gap-5 md:grid-cols-2" style={{ perspective: 1200 }}>
          {home.tools.map(({ title, text }, i) => (
            <Rise key={title} delay={(i % 2) * 0.12}>
              <TiltCard className="h-full">
                <div className="h-full rounded-2xl border border-line/20 bg-panel p-7 transition-colors hover:border-brand/50 md:p-8">
                  <ToolSketch index={i} />
                  <h3 className="mt-6 font-display !text-[23px] !font-bold text-ink">{title}</h3>
                  <p className="mt-2 text-[17px] leading-7 text-ink-2">{text}</p>
                </div>
              </TiltCard>
            </Rise>
          ))}
        </div>
      </section>

      <section className="relative border-y border-line/15 bg-well/60 py-20 md:py-28">
        <div className={`${WRAP} grid gap-10 md:grid-cols-2 md:gap-16`}>
          <Title lines={landing.limitsTitle} />
          <ul className="space-y-6">
            {home.limits.map((text) => (
              <li key={text} className="flex gap-4 text-[18px] leading-8 text-ink">
                <X size={20} className="mt-1.5 shrink-0 text-down" aria-hidden />
                {text}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className={`${WRAP} grid items-center gap-12 py-24 md:py-36 lg:grid-cols-2 lg:gap-20`}>
        <div>
          <Title lines={landing.priceTitle} />
          <p className="mt-6 text-[18px] leading-8 text-ink-2">{pricing.lead}</p>
          <Link href="/pricing" className="mt-3 inline-flex min-h-11 items-center text-[17px] font-semibold text-brand underline-offset-4 hover:underline">{landing.priceMore}</Link>
        </div>
        <Rise>
          <div className={`${css.conic} rounded-3xl`}>
            <div className="rounded-[22.5px] bg-panel p-7 md:p-9">
              <h3 className="!text-[17px] font-semibold text-ink-2">{pricing.free.name}</h3>
              <p className="mt-2 font-display text-[60px] font-bold leading-none text-ink">{pricing.free.price}</p>
              <p className="mt-2 text-[16px] text-ink-2">{pricing.free.period}</p>
              <ul className="mt-7 space-y-3.5">
                {pricing.free.points.map((text) => (
                  <li key={text} className="flex gap-3 text-[17px] leading-7 text-ink">
                    <Check size={18} className="mt-1.5 shrink-0 text-brand" aria-hidden />
                    {text}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </Rise>
      </section>

      <section className={`${WRAP} flex flex-col items-center pb-28 pt-4 text-center md:pb-40`}>
        <Mascot size={132} mood="happy" label={auth.mascot} className="mb-8" />
        <Title lines={landing.closingTitle} center />
        <div className="mt-10"><GlowLink href="/signup">{home.primary}</GlowLink></div>
        <p className="mt-5 text-[16px] text-ink-2">{home.note}</p>
      </section>
    </div>
  );
}
