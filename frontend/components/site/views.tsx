"use client";

import { Check } from "lucide-react";
import { CONTACT, useSiteCopy } from "@/lib/site";
import { ButtonLink } from "./Button";
import { MarketFigure } from "./MarketFigure";
import { ClosingCta, PageIntro, Section, SectionTitle } from "./SitePage";

function CheckList({ items }: { items: string[] }) {
  return (
    <ul className="space-y-3">
      {items.map((item) => (
        <li key={item} className="flex gap-3 text-[16px] leading-6 text-ink-2">
          <Check size={17} className="mt-[3px] shrink-0 text-up" aria-hidden />
          {item}
        </li>
      ))}
    </ul>
  );
}

export function FeaturesView() {
  const { features } = useSiteCopy();
  return (
    <>
      <PageIntro title={features.title} lead={features.lead} />
      <Section>
        {features.items.map(({ title, text, points }) => (
          <article key={title} className="grid gap-6 border-t border-line/[0.1] py-10 md:grid-cols-2 md:gap-16 md:py-12">
            <div>
              <h2 className="font-display !text-[27px] !font-bold text-ink">{title}</h2>
              <p className="mt-3 text-[16px] leading-7 text-ink-2">{text}</p>
            </div>
            <CheckList items={points} />
          </article>
        ))}
      </Section>
      <ClosingCta title={features.closingTitle} />
    </>
  );
}

export function DemoView() {
  const { demo } = useSiteCopy();
  return (
    <>
      <PageIntro title={demo.title} lead={demo.lead} />
      <Section className="grid gap-12 lg:grid-cols-[1.5fr_1fr] lg:gap-14">
        <MarketFigure />
        <div>
          <h2 className="font-display !text-[25px] !font-bold text-ink">{demo.readTitle}</h2>
          <ol className="mt-6 space-y-6">
            {demo.read.map(({ title, text }, i) => (
              <li key={title} className="border-l-2 border-line/[0.14] pl-5">
                <h3 className="text-[16px] font-semibold text-ink">{i + 1}. {title}</h3>
                <p className="mt-1.5 text-[16px] leading-7 text-ink-2">{text}</p>
              </li>
            ))}
          </ol>
        </div>
      </Section>
      <ClosingCta title={demo.closingTitle} />
    </>
  );
}

export function PricingView() {
  const { pricing } = useSiteCopy();
  const { free, pro } = pricing;
  return (
    <>
      <PageIntro title={pricing.title} lead={pricing.lead} />
      <Section>
        <div className="grid gap-4 md:grid-cols-2">
          <div className="flex flex-col rounded-[32px] bg-panel p-7 md:p-9">
            <h2 className="font-display !text-[20px] !font-bold text-ink">{free.name}</h2>
            <p className="mt-4 font-display text-[60px] font-bold leading-none text-ink">{free.price}</p>
            <p className="mt-2 text-[14px] text-ink-2">{free.period}</p>
            <div className="my-8 grow"><CheckList items={free.points} /></div>
            <ButtonLink href="/signup" size="lg">{free.cta}</ButtonLink>
            <p className="mt-3 text-center text-[14px] text-ink-2">{free.note}</p>
          </div>
          <div className="flex flex-col rounded-[32px] bg-well p-7 md:p-9">
            <div className="flex items-center justify-between">
              <h2 className="font-display !text-[20px] !font-bold text-ink">{pro.name}</h2>
              <span className="rounded-full bg-raised px-2.5 py-1 text-[14px] font-medium text-ink-2">{pro.badge}</span>
            </div>
            <p className="mt-4 text-[26px] font-semibold leading-[44px] text-ink">{pro.price}</p>
            <p className="mt-2 text-[14px] text-ink-2">{pro.period}</p>
            <div className="my-8 grow"><CheckList items={pro.points} /></div>
            <p className="text-[14px] text-ink-2">{pro.note}</p>
          </div>
        </div>
      </Section>
      <Section className="grid gap-8 pt-20 md:grid-cols-[1fr_1.6fr] md:gap-16 md:pt-28">
        <SectionTitle title={pricing.faqTitle} />
        <dl>
          {pricing.faq.map(({ q, a }) => (
            <div key={q} className="border-t border-line/[0.1] py-6">
              <dt className="text-[17px] font-semibold text-ink">{q}</dt>
              <dd className="mt-2 text-[16px] leading-7 text-ink-2">{a}</dd>
            </div>
          ))}
        </dl>
      </Section>
      <div className="h-20 md:h-28" />
    </>
  );
}

export function AboutView() {
  const { about, home } = useSiteCopy();
  return (
    <>
      <PageIntro title={about.title} lead={about.lead} />
      <Section>
        <div className="max-w-2xl space-y-5 text-[17px] leading-8 text-ink">
          {about.story.map((p) => <p key={p}>{p}</p>)}
        </div>
      </Section>
      <Section className="pt-20 md:pt-28">
        <SectionTitle title={about.principlesTitle} />
        <dl className="mt-10 grid gap-x-14 md:grid-cols-2">
          {about.principles.map(({ title, text }) => (
            <div key={title} className="border-t border-line/[0.1] py-7">
              <dt className="text-[18px] font-semibold text-ink">{title}</dt>
              <dd className="mt-2 text-[16px] leading-7 text-ink-2">{text}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-10 text-[16px] leading-7 text-ink-2">
          <strong className="font-semibold text-ink">{about.contactTitle}.</strong> {about.contactText}{" "}
          <a href={`mailto:${CONTACT.support}`} className="text-brand underline underline-offset-4">{CONTACT.support}</a>
        </p>
      </Section>
      <ClosingCta title={home.closingTitle} />
    </>
  );
}

export function CareersView() {
  const { careers } = useSiteCopy();
  return (
    <>
      <PageIntro title={careers.title} lead={careers.lead} />
      <Section className="pb-24 md:pb-32">
        <ul className="border-t border-line/[0.1]">
          {careers.areas.map(({ title, text }) => (
            <li key={title} className="grid gap-1.5 border-b border-line/[0.1] py-6 md:grid-cols-[240px_1fr] md:gap-6">
              <h2 className="font-display !text-[20px] !font-bold text-ink">{title}</h2>
              <p className="text-[16px] leading-7 text-ink-2">{text}</p>
            </li>
          ))}
        </ul>
        <div className="mt-14 max-w-xl">
          <h2 className="font-display !text-[27px] !font-bold text-ink">{careers.applyTitle}</h2>
          <p className="mt-3 text-[16px] leading-7 text-ink-2">
            {careers.applyText} <span className="text-ink">{CONTACT.careers}</span>
          </p>
          <ButtonLink href={`mailto:${CONTACT.careers}`} className="mt-6">{careers.applyCta}</ButtonLink>
        </div>
      </Section>
    </>
  );
}
