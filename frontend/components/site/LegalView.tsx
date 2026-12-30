"use client";

import { useI18n } from "@/lib/i18n";
import { CONTACT, useSiteCopy } from "@/lib/site";
import { legalEn } from "@/lib/site/legal.en";
import { legalTr, type LegalDocument, type LegalKey } from "@/lib/site/legal.tr";
import { PageIntro, Section } from "./SitePage";

export function LegalView({ doc }: { doc: LegalKey }) {
  const { locale } = useI18n();
  const { legalUi } = useSiteCopy();
  const { title, lead, updated, contact, sections }: LegalDocument = (locale === "tr" ? legalTr : legalEn)[doc] as LegalDocument;
  return (
    <>
      <PageIntro title={title} lead={lead}>
        <p className="mt-5 text-[14px] text-ink-2">{legalUi.updated}: {updated}</p>
      </PageIntro>
      <Section className="grid gap-12 pb-24 lg:grid-cols-[220px_minmax(0,1fr)] lg:gap-20 lg:pb-32">
        <nav aria-label={legalUi.contents} className="hidden self-start lg:sticky lg:top-24 lg:block">
          <p className="text-[14px] font-semibold text-ink">{legalUi.contents}</p>
          <ul className="mt-4 space-y-2.5 border-l border-line/[0.1] pl-4">
            {sections.map((s) => (
              <li key={s.id}><a href={`#${s.id}`} className="text-[14px] leading-5 text-ink-2 transition-colors hover:text-ink">{s.title}</a></li>
            ))}
          </ul>
        </nav>
        <div className="max-w-2xl space-y-12">
          {sections.map(({ id, title: heading, paragraphs, items }) => (
            <section key={id} id={id} className="scroll-mt-24">
              <h2 className="font-display !text-[25px] !font-bold text-ink">{heading}</h2>
              {paragraphs?.map((p) => <p key={p} className="mt-4 text-[16px] leading-7 text-ink-2">{p}</p>)}
              {items && (
                <dl className="mt-5 space-y-4">
                  {items.map(({ term, text }) => (
                    <div key={term} className="text-[16px] leading-7">
                      <dt className="font-semibold text-ink">{term}</dt>
                      <dd className="text-ink-2">{text}</dd>
                    </div>
                  ))}
                </dl>
              )}
            </section>
          ))}
          <p className="border-t border-line/[0.1] pt-6 text-[15px] text-ink-2">
            {legalUi.contact}: <a href={`mailto:${CONTACT[contact]}`} className="text-brand underline underline-offset-4">{CONTACT[contact]}</a>
          </p>
        </div>
      </Section>
    </>
  );
}
