"use client";

import { Building2 } from "lucide-react";
import { useNeuralLocale } from "@/components/neural/i18n";
import { LoadingRows, PageShell, Panel, StateMessage, TH } from "@/components/ui/PageShell";
import { useRemoteStatus } from "@/lib/api/evolution";
import { CORE_MARKETS, useFeedStatus } from "@/lib/api/market";

function BoxStatus() {
  const { L } = useNeuralLocale();
  const { data } = useRemoteStatus();
  // Uç giriş ister; oturum yoksa bölüm gösterilmez.
  if (!data) return null;
  const mt5 = data.meta?.mt5;
  const rows: [string, string, boolean | null][] = [
    [L("İşlem bilgisayarı", "Trading machine"), data.online ? L("Çevrimiçi", "Online") : L("Çevrimdışı", "Offline"), data.online],
    ["MetaTrader 5", mt5 === undefined ? L("Bilinmiyor", "Unknown") : mt5 ? L("Bağlı", "Connected") : L("Bağlı değil", "Not connected"), mt5 ?? null],
    [L("Açık pozisyon", "Open positions"), String(data.meta?.open_positions ?? "—"), null],
  ];
  return (
    <Panel className="mb-6 divide-y divide-white/[0.06]">
      {rows.map(([label, value, ok]) => (
        <div key={label} className="flex justify-between gap-4 p-4 text-sm">
          <span className="text-ink-2">{label}</span>
          <span className={`font-medium ${ok === null ? "text-ink" : ok ? "text-up" : "text-down"}`}>{value}</span>
        </div>
      ))}
      {data.health?.issues?.map((i) => <p key={i.code} className="p-4 text-sm text-warn">{i.message}</p>)}
    </Panel>
  );
}

export default function BrokersPage() {
  const { L, locale } = useNeuralLocale();
  const { data, isLoading } = useFeedStatus();
  const when = new Intl.DateTimeFormat(locale === "tr" ? "tr-TR" : "en-GB", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });

  return (
    <PageShell
      icon={Building2}
      title={L("Broker Bağlantısı", "Broker Connection")}
      subtitle={L("MetaTrader hesabınızın ve fiyat akışının durumu.", "Status of your MetaTrader account and its price feed.")}
    >
      <BoxStatus />
      {isLoading ? <LoadingRows rows={4} /> : !data ? <StateMessage mood="worried">{L("Fiyat akışının durumu alınamıyor.", "The price feed status can't be loaded.")}</StateMessage> : (
        <Panel className="overflow-x-auto">
          <table className="w-full min-w-[480px] text-sm">
            <thead>
              <tr className="border-b border-white/[0.08]">
                <th className={`${TH} text-left`}>{L("Sembol", "Symbol")}</th>
                <th className={`${TH} text-left`}>{L("Fiyat kaynağı", "Price source")}</th>
                <th className={`${TH} text-left`}>{L("Son mum", "Last candle")}</th>
                <th className={`${TH} text-right`}>{L("Durum", "Status")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.06]">
              {CORE_MARKETS.map((m) => {
                const st = data.price_staleness?.[m.code];
                const source = data.price_sources?.[m.code];
                const fresh = Boolean(st?.latest_candle) && !st?.stale;
                return (
                  <tr key={m.code}>
                    <td className="p-4 font-semibold">{m.name[locale === "tr" ? 0 : 1]}</td>
                    <td className="p-4 text-ink-2">{!source ? "—" : source.startsWith("mt5") ? "MetaTrader 5" : source}</td>
                    <td className="p-4 font-mono text-ink-2">{st?.latest_candle ? when.format(new Date(st.latest_candle)) : "—"}</td>
                    <td className={`p-4 text-right ${fresh ? "text-up" : "text-warn"}`}>{fresh ? L("Güncel", "Fresh") : L("Gecikmeli", "Delayed")}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Panel>
      )}
    </PageShell>
  );
}
