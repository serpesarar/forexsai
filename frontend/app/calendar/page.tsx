"use client";

import { useMemo, useState } from "react";
import { Mascot } from "@/components/feedback/Mascot";
import { useNeuralLocale } from "@/components/neural/i18n";
import { LoadingRows, PageShell, Panel, Pills, StateMessage } from "@/components/ui/PageShell";
import { useLiveCalendar, type CalendarEvent } from "@/lib/api/liveCalendar";
import { RHINO_WEEK_MS, useGrayRhino } from "@/lib/market/grayRhino";

type ImpactFilter = "all" | "High" | "Medium" | "Low";

function groupByDay(events: CalendarEvent[], locale: string): [string, CalendarEvent[]][] {
  const fmt = new Intl.DateTimeFormat(locale === "tr" ? "tr-TR" : "en-GB", { weekday: "long", day: "numeric", month: "long" });
  const days = new Map<string, CalendarEvent[]>();
  for (const e of events) {
    const day = fmt.format(new Date(e.timestamp));
    days.set(day, [...(days.get(day) ?? []), e]);
  }
  return Array.from(days.entries());
}

function DayList({ events, locale }: { events: CalendarEvent[]; locale: string }) {
  const { L } = useNeuralLocale();
  const time = new Intl.DateTimeFormat(locale === "tr" ? "tr-TR" : "en-GB", { hour: "2-digit", minute: "2-digit" });
  const impact: Record<string, { text: string; badge: string }> = {
    High: { text: L("Yüksek etki", "High impact"), badge: "bg-warn font-semibold text-canvas" },
    Medium: { text: L("Orta etki", "Medium impact"), badge: "bg-warn/20 text-warn" },
    Low: { text: L("Düşük etki", "Low impact"), badge: "bg-raised text-ink-2" },
    Holiday: { text: L("Tatil", "Holiday"), badge: "bg-raised text-ink-2" },
  };
  return (
    <Panel>
      <ul className="divide-y divide-line/[0.08] px-5 md:px-6">
        {events.map((e) => {
          const past = Date.parse(e.timestamp) < Date.now();
          const numbers = [e.forecast && L(`Beklenti ${e.forecast}`, `Forecast ${e.forecast}`), e.previous && L(`önceki ${e.previous}`, `previous ${e.previous}`)].filter(Boolean).join(", ");
          return (
            <li key={e.id} className="flex flex-wrap items-baseline gap-x-4 gap-y-1.5 py-4">
              <time dateTime={e.timestamp} className={`w-14 shrink-0 text-[17px] tabular-nums ${past ? "text-ink-2" : "font-semibold"}`}>{time.format(new Date(e.timestamp))}</time>
              <span className="min-w-0 flex-1 basis-52">
                <span className={`block text-[17px] leading-6 ${past ? "text-ink-2" : ""}`}><span lang="en">{e.title}</span> <span className="text-ink-2">{e.currency}</span></span>
                {numbers && <span className="block text-[15px] text-ink-2">{numbers}</span>}
              </span>
              <span className={`shrink-0 rounded-full px-3 py-1 text-[14px] max-sm:ml-[72px] ${impact[e.impact]?.badge ?? "bg-raised text-ink-2"}`}>{impact[e.impact]?.text ?? e.impact}</span>
            </li>
          );
        })}
      </ul>
    </Panel>
  );
}

export default function CalendarPage() {
  const { L, locale } = useNeuralLocale();
  const [filter, setFilter] = useState<ImpactFilter>("all");
  const { data, isLoading } = useLiveCalendar();
  const rhino = useGrayRhino(locale === "tr", RHINO_WEEK_MS);
  const days = useMemo(
    () => groupByDay((data?.events ?? []).filter((e) => filter === "all" || e.impact === filter), locale),
    [data, filter, locale],
  );

  return (
    <PageShell
      narrow
      title={L("Bu hafta neler açıklanacak?", "What's coming out this week?")}
      subtitle={L("Saatler senin saatine göre. Yüksek etkililerin çevresinde fiyatlar sert oynayabilir.", "Times are in your time zone. Prices can jump around the high-impact ones.")}
      actions={
        <Pills<ImpactFilter>
          label={L("Etki", "Impact")}
          value={filter}
          onChange={setFilter}
          options={[
            { value: "all", label: L("Tümü", "All") },
            { value: "High", label: L("Yüksek", "High") },
            { value: "Medium", label: L("Orta", "Medium") },
            { value: "Low", label: L("Düşük", "Low") },
          ]}
        />
      }
    >
      {rhino && (
        <div className="mb-8 flex items-center gap-5 rounded-3xl bg-panel px-5 py-5 md:px-6">
          <Mascot mood="curious" size={72} className="shrink-0" />
          <div className="min-w-0">
            <h2 className="font-display !text-[22px] !font-bold leading-tight"><span lang="en">{rhino.title}</span> <span className="text-warn">{rhino.left}</span></h2>
            <p className="mt-1.5 text-[16px] leading-6 text-ink-2">{L("Sıradaki yüksek etkili açıklama. Finansta buna gri gergedan denir: geldiği bellidir, yine de görmezden gelinir.", "The next high-impact release. Finance calls this a gray rhino: you can see it coming, and it still gets ignored.")}</p>
          </div>
        </div>
      )}
      {isLoading ? <LoadingRows />
        : !data?.available ? <StateMessage mood="worried">{L("Takvime şu an ulaşamıyoruz. Birazdan yeniden deneyeceğiz.", "We can't reach the calendar right now. We'll try again shortly.")}</StateMessage>
        : days.length === 0 ? <StateMessage>{L("Bu seçime uyan bir şey yok.", "No events match this filter.")}</StateMessage>
        : (
          <div className="space-y-8">
            {days.map(([day, events]) => (
              <section key={day}>
                <h2 className="mb-3 font-display !text-[22px] !font-bold">{day}</h2>
                <DayList events={events} locale={locale} />
              </section>
            ))}
          </div>
        )}
    </PageShell>
  );
}
