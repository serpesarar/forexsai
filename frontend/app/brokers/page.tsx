"use client";

import { useNeuralLocale } from "@/components/neural/i18n";
import { LoadingRows, PageShell, Panel, StateMessage } from "@/components/ui/PageShell";
import { useRemoteStatus } from "@/lib/api/evolution";
import { CORE_MARKETS, useFeedStatus } from "@/lib/api/market";
import { marketName } from "@/lib/market/names";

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
    <Panel className="mb-6 divide-y divide-line/[0.08]">
      {rows.map(([label, value, ok]) => (
        <div key={label} className="flex justify-between gap-4 px-6 py-4 text-[16px]">
          <span className="text-ink-2">{label}</span>
          <span className={`font-medium ${ok === null ? "text-ink" : ok ? "text-up" : "text-down"}`}>{value}</span>
        </div>
      ))}
      {data.health?.issues?.map((i) => <p key={i.code} className="px-6 py-3.5 text-[16px] text-warn">{i.message}</p>)}
    </Panel>
  );
}

export default function BrokersPage() {
  const { L, locale } = useNeuralLocale();
  const { data, isLoading } = useFeedStatus();
  const when = new Intl.DateTimeFormat(locale === "tr" ? "tr-TR" : "en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });

  return (
    <PageShell
      narrow
      title={L("Fiyatlar taze mi?", "Are prices fresh?")}
      subtitle={L("Fiyatların nereden geldiği ve en son ne zaman yenilendiği.", "Where prices come from and when they last updated.")}
    >
      <BoxStatus />
      {isLoading ? <LoadingRows rows={4} /> : !data ? <StateMessage mood="worried">{L("Bunu şu an öğrenemedik.", "We couldn't check that right now.")}</StateMessage> : (
        <Panel>
          <ul className="divide-y divide-line/[0.08] px-6">
            {CORE_MARKETS.map((m) => {
              const st = data.price_staleness?.[m.code];
              const source = data.price_sources?.[m.code];
              const fresh = Boolean(st?.latest_candle) && !st?.stale;
              return (
                <li key={m.code} className="flex items-center justify-between gap-4 py-4">
                  <span>
                    <span className="block text-[17px] font-semibold">{marketName(m.code, locale === "tr")}</span>
                    <span className="block text-[15px] leading-6 text-ink-2">{[source && (source.startsWith("mt5") ? "MetaTrader 5" : source), st?.latest_candle && when.format(new Date(st.latest_candle))].filter(Boolean).join(", ") || "—"}</span>
                  </span>
                  <span className={`text-[16px] font-medium ${fresh ? "text-up" : "text-warn"}`}>{fresh ? L("Taze", "Fresh") : L("Gecikiyor", "Delayed")}</span>
                </li>
              );
            })}
          </ul>
        </Panel>
      )}
    </PageShell>
  );
}
