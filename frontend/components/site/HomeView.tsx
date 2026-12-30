"use client";

import { X } from "lucide-react";
import { useSiteCopy } from "@/lib/site";
import { ButtonLink } from "./Button";
import { LivePrices } from "./LivePrices";
import { MarketFigure } from "./MarketFigure";
import { ModelChorus } from "./ModelChorus";
import { ClosingCta, Section, SectionTitle, useDocumentTitle } from "./SitePage";
import { ToolSketch } from "./ToolSketch";

export function HomeView() {
  const { home } = useSiteCopy();
  useDocumentTitle(home.title);
  return (
    <>
      <Section className="grid items-center gap-10 pb-14 pt-8 md:pb-20 md:pt-14 lg:grid-cols-[1fr_1.05fr] lg:gap-16">
        <div>
          <h1 className="text-balance font-display !text-[46px] !font-bold !leading-[1.02] text-ink md:!text-[72px]">{home.title}</h1>
          <p className="mt-6 max-w-xl text-[18px] leading-8 text-ink-2">{home.lead}</p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <ButtonLink href="/signup" size="lg">{home.primary}</ButtonLink>
            <ButtonLink href="/demo" size="lg" variant="secondary">{home.secondary}</ButtonLink>
          </div>
          <p className="mt-4 text-[15px] text-ink-2">{home.note}</p>
        </div>
        <ModelChorus />
      </Section>

      <LivePrices />

      <Section className="grid items-center gap-10 py-20 md:py-28 lg:grid-cols-[1.25fr_1fr] lg:gap-16">
        <MarketFigure />
        <div>
          <SectionTitle title={home.flowTitle} />
          <ol className="mt-8 space-y-7">
            {home.flow.map(({ title, text }, i) => (
              <li key={title} className="flex gap-4">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-raised font-display text-lg font-bold text-warn" aria-hidden>{i + 1}</span>
                <div>
                  <h3 className="!text-[19px] font-semibold text-ink">{title}</h3>
                  <p className="mt-1 text-[16px] leading-7 text-ink-2">{text}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </Section>

      <Section>
        <SectionTitle title={home.toolsTitle} />
        <div className="mt-10 grid gap-5 md:grid-cols-2">
          {home.tools.map(({ title, text }, i) => (
            <div key={title} className="flex flex-col gap-6 rounded-3xl bg-panel p-7 sm:flex-row sm:items-center">
              <div className="shrink-0 sm:w-[190px]"><ToolSketch index={i} /></div>
              <div>
                <h3 className="font-display !text-[21px] !font-bold text-ink">{title}</h3>
                <p className="mt-1.5 text-[16px] leading-7 text-ink-2">{text}</p>
              </div>
            </div>
          ))}
        </div>
      </Section>

      <Section className="grid gap-10 pt-20 md:grid-cols-2 md:gap-16 md:pt-28">
        <SectionTitle title={home.limitsTitle} lead={home.limitsLead} />
        <ul className="space-y-5">
          {home.limits.map((item) => (
            <li key={item} className="flex gap-4 text-[17px] leading-7 text-ink">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-raised text-ink-2"><X size={17} aria-hidden /></span>
              {item}
            </li>
          ))}
        </ul>
      </Section>

      <ClosingCta title={home.closingTitle} text={home.closingText} />
    </>
  );
}
