"use client";

import { useState } from "react";
import Link from "next/link";
import { FeedbackModal } from "@/components/FeedbackModal";
import { CONTACT, useSiteCopy } from "@/lib/site";
import { useI18n } from "@/lib/i18n";
import { SAI_STORY } from "@/lib/site/saiStory";
import { Logo } from "@/components/layout/Logo";

const LINK = "inline-flex min-h-11 items-center rounded text-[15px] text-ink-2 transition-colors hover:text-ink";

export function SiteFooter() {
  const { nav, footer } = useSiteCopy();
  const { locale } = useI18n();
  const [feedbackOpen, setFeedbackOpen] = useState(false);
  const columns = [
    { title: footer.product, links: [["/features", nav.features], ["/demo", nav.demo], ["/pricing", nav.pricing]] },
    { title: footer.company, links: [["/about", nav.about], ["/sai", SAI_STORY[locale === "tr" ? "tr" : "en"].footer], ["/careers", footer.careers]] },
    { title: footer.legal, links: [["/privacy", footer.privacy], ["/terms", footer.terms], ["/risk", footer.risk]] },
  ];

  return (
    <footer className="bg-well">
      <div className="mx-auto max-w-6xl px-5 py-14 md:px-8">
        <div className="grid gap-10 md:grid-cols-[1.6fr_1fr_1fr_1fr]">
          <div>
            <Logo href="/welcome" />
            <p className="mt-4 max-w-xs text-[14px] leading-6 text-ink-2">{footer.tagline}</p>
          </div>
          {columns.map(({ title, links }) => (
            <div key={title}>
              <h2 className="!text-[15px] font-semibold text-ink">{title}</h2>
              <ul className="mt-2">
                {links.map(([href, label]) => (
                  <li key={href}><Link href={href} className={LINK}>{label}</Link></li>
                ))}
                {title === footer.company && (
                  <>
                    <li><a href={`mailto:${CONTACT.support}`} className={LINK}>{footer.support}</a></li>
                    <li><button type="button" onClick={() => setFeedbackOpen(true)} className={LINK}>{footer.feedback}</button></li>
                  </>
                )}
              </ul>
            </div>
          ))}
        </div>
        <div className="mt-12 border-t border-line/[0.08] pt-6 text-[14px] leading-6 text-ink-2">
          <p className="max-w-3xl">{footer.disclaimer}</p>
          <p className="mt-4">© 2026 ForexSAI. {footer.rights}</p>
        </div>
      </div>
      <FeedbackModal isOpen={feedbackOpen} onClose={() => setFeedbackOpen(false)} />
    </footer>
  );
}
