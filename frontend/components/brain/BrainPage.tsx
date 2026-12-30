"use client";

/** İkinci beyin: sistemin bildikleri, şu anki görüşü ve denediği fikirler. */
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { errorText, num, SMALL } from "@/components/ai-ops/shared";
import { toast, Toaster } from "@/components/evolution/toast";
import { Mascot } from "@/components/feedback/Mascot";
import { Details, LoadingRows, PageShell, Pills, PRIMARY, StateMessage } from "@/components/ui/PageShell";
import { secondBrainApi } from "@/lib/api/secondBrain";
import BrainIdeas from "./BrainIdeas";
import BrainMemory from "./BrainMemory";
import BrainNews from "./BrainNews";
import BrainNotes from "./BrainNotes";
import BrainToday from "./BrainToday";

type Tab = "today" | "memory" | "news" | "ideas" | "notes";
const TABS: { value: Tab; label: string }[] = [
  { value: "today", label: "Bugün" }, { value: "memory", label: "Bildikleri" }, { value: "news", label: "Haberler" },
  { value: "ideas", label: "Denediği fikirler" }, { value: "notes", label: "Notlar" },
];
const ACTIONS = {
  sync: { run: () => secondBrainApi.syncNow(), done: "Bilgiler yenilendi." },
  train: { run: () => secondBrainApi.trainHistorical(), done: "Geçmişle çalışmaya başladı." },
  evaluate: { run: () => secondBrainApi.evaluateNow(), done: "Yeniden değerlendirdi." },
};

export default function BrainPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<Tab>("today");
  const overview = useQuery({
    queryKey: ["brain", "overview"], queryFn: () => secondBrainApi.getOverview(),
    refetchInterval: (q) => (q.state.data?.training?.status === "running" ? 3500 : 60000),
  });
  const activity = useQuery({ queryKey: ["brain", "activity"], queryFn: () => secondBrainApi.getActivity(30), enabled: tab === "today" });
  const inbox = useQuery({ queryKey: ["brain", "inbox"], queryFn: () => secondBrainApi.getAntigravityInbox(), enabled: tab === "today" });
  const graph = useQuery({ queryKey: ["brain", "graph"], queryFn: () => secondBrainApi.getGraph(), enabled: tab === "memory" });
  const news = useQuery({ queryKey: ["brain", "news"], queryFn: () => secondBrainApi.getNewsReactions(), enabled: tab === "news" });
  const ideas = useQuery({ queryKey: ["brain", "ideas"], queryFn: () => secondBrainApi.getHypotheses(), enabled: tab === "ideas" });
  const notes = useQuery({ queryKey: ["brain", "notes"], queryFn: () => secondBrainApi.getWiki(), enabled: tab === "notes" });
  const action = useMutation({
    mutationFn: (key: keyof typeof ACTIONS) => ACTIONS[key].run() as Promise<unknown>,
    onSuccess: (_, key) => {
      toast.success(ACTIONS[key].done);
      void qc.invalidateQueries({ queryKey: ["brain"] });
    },
    onError: (e) => toast.error(/40[13]/.test(errorText(e)) ? "Bunun için yönetici hesabı gerekiyor." : `Olmadı: ${errorText(e)}`),
  });

  const current = { today: overview, memory: graph, news, ideas, notes }[tab];
  const k = overview.data?.kpis;
  const training = overview.data?.training;
  const running = training?.status === "running";

  return (
    <PageShell title="İkinci beyin" subtitle="Sistem ne biliyor, bugün ne düşünüyor ve neyi deniyor?">
      <Toaster />
      {k && (
        <div className="mb-8 flex items-center gap-4 rounded-3xl bg-panel px-6 py-5">
          <Mascot mood={running ? "curious" : "idle"} size={56} />
          <p className="text-[17px] leading-7">
            {running ? `Geçmişe çalışıyor, yüzde ${num(training?.progress_pct)} bitti. ` : ""}
            {num(k.total_nodes)} şey biliyor ve {num(k.total_episodes)} anı saklıyor. {num(k.live_strategies)} kural canlıda, {num(k.shadow_strategies)} kural denemede.
          </p>
        </div>
      )}
      <div className="mb-8"><Pills<Tab> label="Bölüm" value={tab} onChange={setTab} options={TABS} /></div>
      {current.isError ? (
        <StateMessage mood="worried" action={<button type="button" className={PRIMARY} onClick={() => void current.refetch()}>Yeniden dene</button>}>Bu bölümü açamadık.</StateMessage>
      ) : !current.data ? <LoadingRows rows={5} /> : (
        <>
          {tab === "today" && overview.data && <BrainToday data={overview.data} activity={activity.data?.events ?? []} inbox={inbox.data?.pending_events ?? []} />}
          {tab === "memory" && graph.data && <BrainMemory nodes={graph.data.nodes} edges={graph.data.edges} />}
          {tab === "news" && news.data && <BrainNews phases={news.data.live_phases ?? []} tracked={news.data.live_tracked ?? []} profiles={news.data.profiles ?? []} />}
          {tab === "ideas" && ideas.data && <BrainIdeas passed={ideas.data.candidates ?? []} failed={ideas.data.graveyard ?? []} />}
          {tab === "notes" && notes.data && <BrainNotes pages={notes.data.pages ?? []} />}
        </>
      )}
      <div className="mt-10">
        <Details title="Bakım">
          <p className="mb-4 text-[15px] leading-6 text-ink-2">Bu işleri yalnız yönetici hesabı başlatabilir.</p>
          <div className="flex flex-wrap gap-3">
            <button type="button" className={SMALL} disabled={action.isPending} onClick={() => action.mutate("sync")}>Bilgileri yenile</button>
            <button type="button" className={SMALL} disabled={action.isPending || running} onClick={() => action.mutate("train")}>Geçmişle çalıştır</button>
            <button type="button" className={SMALL} disabled={action.isPending} onClick={() => action.mutate("evaluate")}>Yeniden değerlendir</button>
          </div>
        </Details>
      </div>
    </PageShell>
  );
}
