"use client";

import Link from "next/link";
import { useState } from "react";
import { LoadingRows, PageShell, Pills, PRIMARY, SECONDARY, Stat, StateMessage } from "@/components/ui/PageShell";
import { useAdminMetrics, useAdminReports } from "@/lib/api";

interface Report { id: string | number; type: string; message: string; email?: string | null; user_id?: string | null; created_at: string; status: string }
type Filter = "all" | "pending" | "resolved";

const TYPE: Record<string, { label: string; tone: string }> = {
  bug: { label: "Hata", tone: "bg-down/15 text-down" },
  feature: { label: "Öneri", tone: "bg-info/15 text-info" },
};
const STATUS: Record<string, string> = { pending: "Bekliyor", resolved: "Çözüldü" };
const when = (iso: string) => new Date(iso).toLocaleDateString("tr-TR", { day: "numeric", month: "long", year: "numeric" });
const count = (n: number | undefined) => (n === undefined ? "—" : n.toLocaleString("tr-TR"));

function ReportCard({ r }: { r: Report }) {
  const type = TYPE[r.type] ?? { label: "Mesaj", tone: "bg-raised text-ink-2" };
  return (
    <li className="rounded-3xl bg-panel px-6 py-5">
      <div className="mb-2 flex flex-wrap items-center gap-3 text-[15px]">
        <span className={`rounded-full px-3 py-1 text-[14px] font-medium ${type.tone}`}>{type.label}</span>
        <span className={r.status === "pending" ? "font-medium text-warn" : "text-ink-2"}>{STATUS[r.status] ?? r.status}</span>
      </div>
      <p className="whitespace-pre-wrap break-words text-[17px] leading-7">{r.message}</p>
      <p className="mt-2 break-words text-[15px] text-ink-2">{r.email || (r.user_id ? `Kullanıcı ${r.user_id}` : "Adını bırakmamış")}, {when(r.created_at)}</p>
    </li>
  );
}

export default function AdminContent() {
  const metrics = useAdminMetrics();
  const reports = useAdminReports();
  const [filter, setFilter] = useState<Filter>("all");
  const all = (reports.data ?? []) as Report[];
  const shown = all.filter((r) => filter === "all" || r.status === filter);
  const m = metrics.data;

  return (
    <PageShell title="Yönetim" subtitle="Kaç kişi burada ve sana ne yazdılar?" actions={<Link href="/admin/ai-ops" className={SECONDARY}>Yapay zekâ önerileri</Link>}>
      {!metrics.isError && (
        <div className="mb-10 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Stat label="Üye" value={count(m?.total_users)} />
          <Stat label="Son 24 saatte gelen" value={count(m?.active_users_24h)} />
          <Stat label="Yanıt bekleyen mesaj" value={count(m?.pending_reports)} tone={m?.pending_reports ? "text-warn" : "text-ink"} />
          <Stat label="Toplam mesaj" value={count(m?.total_reports)} />
        </div>
      )}
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-display !text-[26px] !font-bold">Sana yazılanlar</h2>
        <Pills<Filter> label="Göster" value={filter} onChange={setFilter} options={[{ value: "all", label: "Hepsi" }, { value: "pending", label: "Bekleyen" }, { value: "resolved", label: "Çözülen" }]} />
      </div>
      {reports.isLoading ? <LoadingRows rows={4} />
        : reports.isError ? (
          <StateMessage mood="worried" action={<button type="button" className={PRIMARY} onClick={() => { void reports.refetch(); void metrics.refetch(); }}>Yeniden dene</button>}>
            Mesajları açamadık. Bu sayfa için yönetici hesabı gerekiyor.
          </StateMessage>
        ) : shown.length === 0 ? <StateMessage>{all.length ? "Bu seçimde mesaj yok." : "Henüz kimse yazmadı."}</StateMessage>
        : <ul className="space-y-3">{shown.map((r) => <ReportCard key={r.id} r={r} />)}</ul>}
    </PageShell>
  );
}
