"use client";

/** Evrim sayfası: sistemin sonuçları, canlı bot, analizler ve yapılacaklar. Yalnız site sahibine açık. */
import { useEffect, useState } from "react";
import { Mascot } from "@/components/feedback/Mascot";
import { PageShell, Pills, SECONDARY } from "@/components/ui/PageShell";
import { useOverview, type Overview } from "@/lib/api/evolution";
import AnalysisRunner from "./AnalysisRunner";
import BacklogPanel from "./BacklogPanel";
import ChangelogFeed from "./ChangelogFeed";
import CommandPalette from "./CommandPalette";
import LessonsPanel from "./LessonsPanel";
import PerformanceBoard from "./PerformanceBoard";
import RemoteBotBoard from "./RemoteBotBoard";
import { ShadowSection } from "./ShadowBoard";
import SystemMap from "./SystemMap";
import { emitOpenRun, onGoToSection } from "./events";
import { Toaster } from "./toast";

type Tab = "results" | "bot" | "analyse" | "todo" | "system";

const TABS: { value: Tab; label: string }[] = [
  { value: "results", label: "Sonuçlar" },
  { value: "bot", label: "Canlı bot" },
  { value: "analyse", label: "Analiz et" },
  { value: "todo", label: "Yapılacaklar" },
  { value: "system", label: "Sistem" },
];
const SECTION_TAB: Record<string, Tab> = {
  performans: "results", golge: "results", "canli-bot": "bot", analiz: "analyse", dersler: "analyse", bekleyen: "todo", degisiklik: "todo", harita: "system",
};
const DAYS = [7, 30, 90, 365];

function Greeting({ overview, failed, retry }: { overview: Overview | undefined; failed: boolean; retry: () => void }) {
  if (failed) {
    return (
      <div role="alert" className="mb-8 flex flex-wrap items-center gap-4 rounded-3xl bg-panel px-6 py-5">
        <Mascot mood="worried" size={56} />
        <p className="min-w-0 flex-1 basis-60 text-[17px] leading-7">Sunucuya ulaşamıyoruz. Gördüklerin eski kalmış olabilir.</p>
        <button type="button" onClick={retry} className={SECONDARY}>Yeniden dene</button>
      </div>
    );
  }
  if (!overview) return null;
  const { backlog_pending: waiting, lessons_active: lessons } = overview.counts;
  const running = overview.active_runs.length;
  return (
    <div className="mb-8 flex items-center gap-4 rounded-3xl bg-panel px-6 py-5">
      <Mascot mood={running ? "curious" : "idle"} size={56} />
      <p className="text-[17px] leading-7">
        {running ? `Şu an ${running} analiz çalışıyor. ` : "Şu an çalışan analiz yok. "}
        {waiting ? `${waiting} iş seni bekliyor. ` : "Bekleyen işin yok. "}
        {lessons ? `Modeller ${lessons} dersi aklında tutuyor.` : "Modellere henüz ders verilmedi."}
      </p>
    </div>
  );
}

export default function EvolutionContent() {
  const [tab, setTab] = useState<Tab>("results");
  const [days, setDays] = useState(30);
  const [target, setTarget] = useState<string | null>(null);
  const { data: overview, isError, refetch } = useOverview(days);

  useEffect(() => onGoToSection((id) => {
    setTab(SECTION_TAB[id] ?? "results");
    setTarget(id);
  }), []);
  useEffect(() => {
    if (!target) return;
    document.getElementById(target)?.scrollIntoView({ behavior: "smooth", block: "start" });
    setTarget(null);
  }, [target, tab]);

  return (
    <PageShell title="Evrim" subtitle="Sistem ne kadar tutturuyor, nerede yanılıyor ve sırada ne var?" actions={<CommandPalette onOpenRun={emitOpenRun} />}>
      <Toaster />
      <Greeting overview={overview} failed={isError} retry={() => void refetch()} />
      <div className="mb-8 flex flex-wrap items-center gap-3">
        <Pills<Tab> label="Bölüm" value={tab} onChange={setTab} options={TABS} />
        {(tab === "results" || tab === "bot") && (
          <Pills<number> label="Dönem" value={days} onChange={setDays} options={DAYS.map((d) => ({ value: d, label: d === 365 ? "1 yıl" : `${d} gün` }))} />
        )}
      </div>
      {tab === "results" && <div className="space-y-14"><PerformanceBoard overview={overview} /><ShadowSection days={days} /></div>}
      {tab === "bot" && <RemoteBotBoard days={days} />}
      {/* Çıktı penceresi her sekmeden açılabildiği için bu bölüm hep yüklü kalır. */}
      <div hidden={tab !== "analyse"} className="space-y-14"><AnalysisRunner /><LessonsPanel /></div>
      {tab === "todo" && <div className="space-y-14"><BacklogPanel /><ChangelogFeed /></div>}
      {tab === "system" && <SystemMap />}
    </PageShell>
  );
}
