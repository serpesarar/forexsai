"use client";

import { useEffect, type ReactNode } from "react";
import { Mascot } from "@/components/feedback/Mascot";
import { useSiteCopy } from "@/lib/site";
import { ButtonLink } from "./Button";

export function useDocumentTitle(title: string) {
  useEffect(() => {
    document.title = `${title} | ForexSAI`;
  }, [title]);
}

export function Section({ children, className = "", id }: { children: ReactNode; className?: string; id?: string }) {
  return (
    <section id={id} className={`mx-auto max-w-6xl px-5 md:px-8 ${className}`}>
      {children}
    </section>
  );
}

export function SectionTitle({ title, lead }: { title: string; lead?: string }) {
  return (
    <div className="max-w-2xl">
      <h2 className="text-balance font-display !text-[32px] !font-bold !leading-[1.1] text-ink md:!text-[42px]">{title}</h2>
      {lead && <p className="mt-4 text-[17px] leading-7 text-ink-2">{lead}</p>}
    </div>
  );
}

export function PageIntro({ title, lead, children }: { title: string; lead: string; children?: ReactNode }) {
  useDocumentTitle(title);
  return (
    <Section className="pb-12 pt-16 md:pb-16 md:pt-24">
      <h1 className="max-w-3xl text-balance font-display !text-[40px] !font-bold !leading-[1.05] text-ink md:!text-[60px]">{title}</h1>
      <p className="mt-5 max-w-2xl text-[18px] leading-8 text-ink-2">{lead}</p>
      {children}
    </Section>
  );
}

export function ClosingCta({ title, text }: { title: string; text?: string }) {
  const { home } = useSiteCopy();
  return (
    <Section className="py-20 md:py-28">
      <div className="flex flex-col gap-8 rounded-[32px] bg-panel p-7 md:flex-row md:items-center md:p-12">
        <Mascot size={104} mood="curious" className="shrink-0" />
        <div className="max-w-xl flex-1">
          <h2 className="text-balance font-display !text-[30px] !font-bold !leading-tight text-ink md:!text-[38px]">{title}</h2>
          <p className="mt-3 text-[17px] leading-7 text-ink-2">{text ?? home.note}</p>
        </div>
        <ButtonLink href="/signup" size="lg" className="shrink-0 md:ml-auto">{home.primary}</ButtonLink>
      </div>
    </Section>
  );
}
