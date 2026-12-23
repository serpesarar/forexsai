"use client";

import Link from "next/link";
import { CalendarClock, Loader2, Newspaper } from "lucide-react";

import NewsImpactPanel from "@/components/news/NewsImpactPanel";
import { useLiveCalendar } from "@/lib/api/liveCalendar";

const IMPACT_LABEL: Record<string, string> = { High: "Yüksek", Medium: "Orta" };

function UpcomingReleases() {
  const { data, isLoading, isError } = useLiveCalendar();
  const now = Date.now();
  const rows = (data?.events ?? []).filter((e) => IMPACT_LABEL[e.impact] && Date.parse(e.timestamp) > now).slice(0, 12);
  return (
    <section className="rounded-xl border border-white/10 bg-slate-900/60">
      <h2 className="flex items-center gap-2 border-b border-white/10 p-3 text-sm font-semibold text-slate-100"><CalendarClock className="h-4 w-4 text-slate-400" /> Bu hafta açıklanacak veriler</h2>
      {isLoading ? (
        <p className="flex items-center justify-center gap-2 p-6 text-sm text-slate-400"><Loader2 className="h-4 w-4 animate-spin" /> Takvim yükleniyor</p>
      ) : isError || !data?.available ? (
        <p className="p-6 text-center text-sm text-red-300">Takvim alınamadı.</p>
      ) : rows.length === 0 ? (
        <p className="p-6 text-center text-sm text-slate-500">Bu hafta önemli veri kalmadı.</p>
      ) : (
        <ul className="grid sm:grid-cols-2">
          {rows.map((e) => (
            <li key={e.id} className="flex items-baseline gap-3 border-b border-white/5 px-4 py-2 text-xs">
              <span className="shrink-0 tabular-nums text-slate-400">{new Date(e.timestamp).toLocaleString("tr-TR", { weekday: "short", hour: "2-digit", minute: "2-digit" })}</span>
              <span className="min-w-0 text-slate-100">{e.currency} {e.title}</span>
              <span className="ml-auto shrink-0 text-slate-400">{IMPACT_LABEL[e.impact]}{e.forecast && ` · beklenti ${e.forecast}`}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export default function NewsImpactPage() {
  return (
    <main className="px-4 py-6 text-slate-100 sm:px-8">
      <div className="mx-auto max-w-[1500px] space-y-4">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="flex items-center gap-2 text-xl font-semibold"><Newspaper className="h-5 w-5 text-slate-400" /> Haber ve mum eşleştirme</h1>
            <p className="max-w-3xl text-sm text-slate-400">Haberin düştüğü mumu ve tepkinin olağana göre büyüklüğünü gösterir. Ayrıntı için bir muma ya da habere tıkla.</p>
          </div>
          <Link href="/haber-akisi" className="text-sm text-blue-300 hover:underline">Canlı haber akışı</Link>
        </header>
        <NewsImpactPanel />
        <UpcomingReleases />
      </div>
    </main>
  );
}
