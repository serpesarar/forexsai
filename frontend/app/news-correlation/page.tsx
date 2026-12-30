"use client";

import Link from "next/link";
import { useNeuralLocale } from "@/components/neural/i18n";
import NewsImpactPanel from "@/components/news/NewsImpactPanel";
import { LoadingRows, PageShell, Panel, SECONDARY } from "@/components/ui/PageShell";
import { useLiveCalendar } from "@/lib/api/liveCalendar";

function UpcomingReleases() {
  const { L, locale } = useNeuralLocale();
  const { data, isLoading, isError } = useLiveCalendar();
  const now = Date.now();
  const rows = (data?.events ?? []).filter((e) => (e.impact === "High" || e.impact === "Medium") && Date.parse(e.timestamp) > now).slice(0, 8);
  return (
    <Panel title={L("Sırada ne var?", "What's next?")} className="mt-6">
      <div className="px-6 pb-6 pt-3">
        {isLoading ? <LoadingRows rows={2} /> : isError || !data?.available || rows.length === 0 ? (
          <p className="text-[16px] text-ink-2">{isError || !data?.available ? L("Takvimi şu an alamadık.", "We couldn't load the calendar.") : L("Bu hafta önemli veri kalmadı.", "No important releases left this week.")}</p>
        ) : (
          <ul className="grid gap-x-10 sm:grid-cols-2">
            {rows.map((e) => (
              <li key={e.id} className="flex items-baseline gap-4 border-b border-line/[0.08] py-3 text-[15px]">
                <time dateTime={e.timestamp} className="w-24 shrink-0 text-ink-2">{new Date(e.timestamp).toLocaleString(locale === "tr" ? "tr-TR" : "en-GB", { weekday: "short", hour: "2-digit", minute: "2-digit" })}</time>
                <span className="min-w-0"><span lang="en">{e.title}</span> <span className="text-ink-2">{e.currency}{e.forecast && L(`, beklenti ${e.forecast}`, `, forecast ${e.forecast}`)}</span></span>
                {e.impact === "High" && <span className="ml-auto shrink-0 text-warn">{L("yüksek etki", "high impact")}</span>}
              </li>
            ))}
          </ul>
        )}
      </div>
    </Panel>
  );
}

export default function NewsImpactPage() {
  const { L } = useNeuralLocale();
  return (
    <PageShell title={L("Haber mi oynattı?", "Did the news move it?")}
      subtitle={L("Haberin düştüğü mumu ve fiyatın normalden ne kadar fazla oynadığını yan yana gösteriyoruz.", "See the candle each story landed on, and how much more than usual the price moved.")}
      actions={<Link href="/haber-akisi" className={SECONDARY}>{L("Canlı haberlere geç", "Go to live news")}</Link>}>
      <NewsImpactPanel />
      <UpcomingReleases />
    </PageShell>
  );
}
