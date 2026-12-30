"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import { Mascot } from "@/components/feedback/Mascot";
import { useI18n } from "@/lib/i18n";
import { useSiteCopy } from "@/lib/site";
import { SAI_STORY } from "@/lib/site/saiStory";
import { ClosingCta, Section, useDocumentTitle } from "./SitePage";
import { SaiScene } from "./SaiScenes";

const REVEAL = { initial: { opacity: 0, y: 36 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, margin: "10000px 0px -60px 0px" }, transition: { duration: 0.7, ease: [0.22, 1, 0.36, 1] as const } };

export function SaiStory() {
  const { locale } = useI18n();
  const { auth } = useSiteCopy();
  const s = SAI_STORY[locale === "tr" ? "tr" : "en"];
  useDocumentTitle(s.kicker);

  return (
    <>
      <Section className="relative flex flex-col items-center pb-10 pt-12 text-center md:pb-16 md:pt-16">
        <span lang="ja" aria-hidden className="pointer-events-none absolute top-0 select-none text-[260px] font-bold leading-none text-brand/[0.08] md:text-[400px]">犀</span>
        <Mascot size={200} label={auth.mascot} className="relative" />
        <p className="relative mt-8 text-[16px] font-medium text-brand">{s.kicker}</p>
        <h1 className="relative mt-3 max-w-3xl text-balance font-display !text-[40px] !font-bold !leading-[1.05] text-ink md:!text-[64px]">{s.title}</h1>
        <p className="relative mt-5 max-w-xl text-[18px] leading-8 text-ink-2">{s.lead}</p>
      </Section>

      <Section className="py-10 md:py-16">
        <ol className="m-0 list-none space-y-20 p-0 md:space-y-32">
          {s.chapters.map(({ title, text }, i) => (
            <motion.li key={title} {...REVEAL} className="grid grid-cols-1 items-center gap-8 md:grid-cols-2 md:gap-16">
              <div className={i % 2 ? "md:order-2" : ""}><SaiScene index={i} /></div>
              <div>
                <p className="text-[15px] font-medium text-brand">{s.chapter} {i + 1}</p>
                <h2 className="mt-2 text-balance font-display !text-[30px] !font-bold !leading-tight text-ink md:!text-[42px]">{title}</h2>
                <p className="mt-4 text-[18px] leading-8 text-ink-2">{text}</p>
              </div>
            </motion.li>
          ))}
        </ol>
      </Section>

      <Section className="pt-12 md:pt-20">
        <div className="border-l-2 border-brand/60 pl-6 md:pl-8">
          <h2 className="font-display !text-[24px] !font-bold text-ink">{s.noteTitle}</h2>
          <p className="mt-3 max-w-2xl text-[17px] leading-7 text-ink-2">{s.note}</p>
          <Link href="/welcome" className="mt-2 inline-flex min-h-11 items-center text-[17px] font-semibold text-brand underline-offset-4 hover:underline">{s.play}</Link>
        </div>
      </Section>
      <ClosingCta title={s.closing} text={s.closingText} />
    </>
  );
}
