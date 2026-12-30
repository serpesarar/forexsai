"use client";

import { motion } from "framer-motion";
import { Mascot } from "@/components/feedback/Mascot";
import { useI18n } from "@/lib/i18n";
import { useSiteCopy } from "@/lib/site";
import { SAI_STORY } from "@/lib/site/saiStory";
import { ClosingCta, Section, useDocumentTitle } from "./SitePage";
import { SaiScene } from "./SaiScenes";

const REVEAL = { initial: { opacity: 0, y: 36 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, margin: "10000px 0px -60px 0px" }, transition: { duration: 0.7, ease: [0.22, 1, 0.36, 1] as const } };
const VOICE = ["text-up", "text-down", "text-brand"];

export function SaiStory() {
  const { locale } = useI18n();
  const { auth } = useSiteCopy();
  const s = SAI_STORY[locale === "tr" ? "tr" : "en"];
  useDocumentTitle(s.kicker);

  return (
    <>
      <Section className="relative flex flex-col items-center pb-10 pt-12 text-center md:pb-16 md:pt-16">
        <span lang="ja" aria-hidden className="pointer-events-none absolute top-0 select-none text-[260px] font-bold leading-none text-brand/[0.08] md:text-[400px]">犀</span>
        <Mascot size={180} label={auth.mascot} className="relative" />
        <h1 className="relative mt-8 font-display !text-[40px] !font-bold !leading-[1.05] text-ink md:!text-[64px]">{s.title.map((line) => <span key={line} className="block">{line}</span>)}</h1>
        <p className="relative mt-5 max-w-xl text-[18px] leading-8 text-ink-2">{s.lead}</p>
        <p className="relative mt-4 max-w-xl text-[16px] leading-7 text-ink-2">{s.name}</p>
      </Section>

      <Section className="py-10 md:py-16">
        <h2 className="text-center font-display !text-[30px] !font-bold !leading-tight text-ink md:!text-[42px]">{s.momentsTitle}</h2>
        <div className="mt-10 space-y-10 md:mt-14 md:space-y-0 md:divide-y md:divide-line/10">
          {s.moments.map(({ when, says }) => (
            <motion.div key={when} {...REVEAL} className="md:grid md:grid-cols-[1.1fr_3fr] md:items-center md:gap-8 md:py-8">
              <h3 className="font-display !text-[21px] !font-bold text-ink">{when}</h3>
              <dl className="mt-4 grid gap-4 sm:grid-cols-3 md:mt-0 md:gap-8">
                {says.map((line, i) => (
                  <div key={s.animals[i]} className="flex items-baseline gap-4 sm:block">
                    <dt className={`w-12 shrink-0 text-[16px] font-semibold ${VOICE[i]}`}>{s.animals[i]}</dt>
                    <dd className={`text-[19px] leading-7 sm:mt-1 ${i === 2 ? "font-semibold text-ink" : "text-ink-2"}`}>{line}</dd>
                  </div>
                ))}
              </dl>
            </motion.div>
          ))}
        </div>
      </Section>

      <Section className="py-10 md:py-16">
        <div className="space-y-20 md:space-y-32">
          {s.chapters.map(({ title, text, factLabel, fact, app }, i) => (
            <motion.section key={title} {...REVEAL} className="grid grid-cols-1 items-center gap-8 md:grid-cols-2 md:gap-16">
              <div className={i % 2 ? "md:order-2" : ""}><SaiScene index={i} /></div>
              <div>
                <h2 className="text-balance font-display !text-[30px] !font-bold !leading-tight text-ink md:!text-[42px]">{title}</h2>
                <p className="mt-4 text-[18px] leading-8 text-ink-2">{text}</p>
                <dl className="mt-6 space-y-4 text-[17px] leading-7">
                  <div><dt className="font-semibold text-ink">{factLabel}</dt><dd className="text-ink-2">{fact}</dd></div>
                  <div><dt className="font-semibold text-brand">{s.inApp}</dt><dd className="text-ink">{app}</dd></div>
                </dl>
              </div>
            </motion.section>
          ))}
        </div>
      </Section>

      <Section className="pt-12 md:pt-20">
        <div className="border-l-2 border-brand/60 pl-6 md:pl-8">
          <h2 className="font-display !text-[24px] !font-bold text-ink">{s.noteTitle}</h2>
          <p className="mt-3 max-w-2xl text-[17px] leading-7 text-ink-2">{s.note}</p>
        </div>
      </Section>
      <ClosingCta title={s.closing} text={s.closingText} />
    </>
  );
}
