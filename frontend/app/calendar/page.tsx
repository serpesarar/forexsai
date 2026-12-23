"use client";

import { Calendar } from "lucide-react";
import { useMemo, useState } from "react";
import { useNeuralLocale } from "@/components/neural/i18n";
import { LoadingRows, PageShell, Panel, Pills, StateMessage, TH } from "@/components/ui/PageShell";
import { useLiveCalendar, type CalendarEvent } from "@/lib/api/liveCalendar";

type ImpactFilter = "all" | "High" | "Medium" | "Low";

const IMPACT_CLASS: Record<string, string> = { High: "text-down", Medium: "text-warn", Low: "text-ink-3", Holiday: "text-ink-3" };

function groupByDay(events: CalendarEvent[], locale: string): [string, CalendarEvent[]][] {
  const fmt = new Intl.DateTimeFormat(locale === "tr" ? "tr-TR" : "en-GB", { weekday: "long", day: "numeric", month: "long" });
  const days = new Map<string, CalendarEvent[]>();
  for (const e of events) {
    const day = fmt.format(new Date(e.timestamp));
    days.set(day, [...(days.get(day) ?? []), e]);
  }
  return Array.from(days.entries());
}

function DayTable({ events, locale }: { events: CalendarEvent[]; locale: string }) {
  const { L } = useNeuralLocale();
  const time = new Intl.DateTimeFormat(locale === "tr" ? "tr-TR" : "en-GB", { hour: "2-digit", minute: "2-digit" });
  const impact: Record<string, string> = { High: L("Yüksek", "High"), Medium: L("Orta", "Medium"), Low: L("Düşük", "Low"), Holiday: L("Tatil", "Holiday") };
  return (
    <Panel className="overflow-x-auto">
      <table className="w-full min-w-[560px] text-sm">
        <thead>
          <tr className="border-b border-white/[0.08]">
            <th className={`${TH} text-left`}>{L("Saat", "Time")}</th>
            <th className={`${TH} text-left`}>{L("Birim", "Currency")}</th>
            <th className={`${TH} text-left`}>{L("Olay", "Event")}</th>
            <th className={`${TH} text-left`}>{L("Etki", "Impact")}</th>
            <th className={`${TH} text-right`}>{L("Beklenti", "Forecast")}</th>
            <th className={`${TH} text-right`}>{L("Önceki", "Previous")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/[0.06]">
          {events.map((e) => {
            const past = Date.parse(e.timestamp) < Date.now();
            return (
              <tr key={e.id} className={past ? "text-ink-3" : "text-ink"}>
                <td className="p-4 font-mono">{time.format(new Date(e.timestamp))}</td>
                <td className="p-4 font-semibold">{e.currency}</td>
                <td className="p-4">{e.title}</td>
                <td className={`p-4 ${IMPACT_CLASS[e.impact] ?? "text-ink-3"}`}>{impact[e.impact] ?? e.impact}</td>
                <td className="p-4 text-right font-mono">{e.forecast || "—"}</td>
                <td className="p-4 text-right font-mono">{e.previous || "—"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Panel>
  );
}

export default function CalendarPage() {
  const { L, locale } = useNeuralLocale();
  const [filter, setFilter] = useState<ImpactFilter>("all");
  const { data, isLoading } = useLiveCalendar();
  const days = useMemo(
    () => groupByDay((data?.events ?? []).filter((e) => filter === "all" || e.impact === filter), locale),
    [data, filter, locale],
  );

  return (
    <PageShell
      icon={Calendar}
      title={L("Ekonomik Takvim", "Economic Calendar")}
      subtitle={L("Bu haftanın yayımlanmış takvimi. Saatler cihazınızın saatine göredir.", "This week's published calendar. Times are in your device's time zone.")}
      actions={
        <Pills<ImpactFilter>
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
      {isLoading ? <LoadingRows />
        : !data?.available ? <StateMessage mood="worried">{L("Takvim kaynağına şu an ulaşılamıyor.", "The calendar source can't be reached right now.")}</StateMessage>
        : days.length === 0 ? <StateMessage>{L("Bu filtreye uyan olay yok.", "No events match this filter.")}</StateMessage>
        : (
          <div className="space-y-8">
            {days.map(([day, events]) => (
              <section key={day}>
                <h2 className="mb-3 text-sm font-semibold text-ink-2">{day}</h2>
                <DayTable events={events} locale={locale} />
              </section>
            ))}
          </div>
        )}
    </PageShell>
  );
}
