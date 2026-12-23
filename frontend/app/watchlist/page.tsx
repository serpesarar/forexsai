"use client";

import { Search, Star } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useNeuralLocale } from "@/components/neural/i18n";
import { LoadingRows, PageShell, Panel, StateMessage, TH } from "@/components/ui/PageShell";
import { CORE_MARKETS, useCoreQuotes, useMacroGauges } from "@/lib/api/market";

const MACRO_ROWS = [{ key: "vix", name: "VIX" }, { key: "dxy", name: "DXY" }] as const;

const fmt = (v: number | null | undefined) =>
  v == null ? "—" : v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const signed = (v: number | null | undefined, suffix = "") => (v == null ? "—" : `${v >= 0 ? "+" : ""}${fmt(v)}${suffix}`);
const tone = (v: number | null | undefined) => (v == null ? "text-ink-3" : v >= 0 ? "text-up" : "text-down");

interface Row {
  id: string; name: string; source: string; href?: string;
  price: number | null; change: number | null; changePct: number | null; high: number | null; low: number | null;
}

function useRows(): { rows: Row[]; isLoading: boolean } {
  const { locale } = useNeuralLocale();
  const quotes = useCoreQuotes();
  const macro = useMacroGauges();
  const core: Row[] = CORE_MARKETS.map((m) => {
    const q = quotes.data?.[m.code];
    return {
      id: m.code, name: m.name[locale === "tr" ? 0 : 1], source: "MT5", href: `/neural/${m.slug}`,
      price: q?.price ?? null, change: q?.change ?? null, changePct: q?.changePct ?? null, high: q?.dayHigh ?? null, low: q?.dayLow ?? null,
    };
  });
  const extra: Row[] = MACRO_ROWS.map((m) => {
    const g = macro.data?.find((x) => x.key === m.key && x.status === "live");
    return { id: m.name, name: m.name, source: "Yahoo", price: g?.value ?? null, change: null, changePct: null, high: null, low: null };
  });
  return { rows: [...core, ...extra], isLoading: quotes.isLoading };
}

export default function WatchlistPage() {
  const { L } = useNeuralLocale();
  const [query, setQuery] = useState("");
  const { rows, isLoading } = useRows();
  const needle = query.trim().toLowerCase();
  const visible = rows.filter((r) => `${r.id} ${r.name}`.toLowerCase().includes(needle));

  return (
    <PageShell
      icon={Star}
      title={L("İzleme Listesi", "Watchlist")}
      subtitle={L("Fiyatlar MetaTrader'dan gelir. Değişim, önceki broker günü kapanışına göredir.", "Prices come from MetaTrader. Change is versus the previous broker-day close.")}
      actions={
        <label className="relative block">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" aria-hidden />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={L("Sembol ara", "Search symbols")}
            aria-label={L("Sembol ara", "Search symbols")}
            className="min-h-[44px] w-full rounded-lg border border-white/[0.08] bg-panel pl-10 pr-4 text-sm text-ink placeholder:text-ink-3 md:w-64"
          />
        </label>
      }
    >
      {isLoading ? <LoadingRows /> : visible.length === 0 ? <StateMessage>{L("Eşleşen sembol yok.", "No matching symbol.")}</StateMessage> : (
        <Panel className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-sm">
            <thead>
              <tr className="border-b border-white/[0.08]">
                <th className={`${TH} text-left`}>{L("Sembol", "Symbol")}</th>
                <th className={`${TH} text-right`}>{L("Fiyat", "Price")}</th>
                <th className={`${TH} hidden text-right sm:table-cell`}>{L("Değişim", "Change")}</th>
                <th className={`${TH} text-right`}>%</th>
                <th className={`${TH} text-right`}>{L("Gün yüksek", "Day high")}</th>
                <th className={`${TH} text-right`}>{L("Gün düşük", "Day low")}</th>
                <th className={`${TH} text-right`}>{L("Kaynak", "Source")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.06]">
              {visible.map((r) => (
                <tr key={r.id}>
                  <td className="p-4 font-semibold">{r.href ? <Link href={r.href} className="hover:underline">{r.name}</Link> : r.name}</td>
                  <td className="p-4 text-right font-mono">{fmt(r.price)}</td>
                  <td className={`hidden p-4 text-right font-mono sm:table-cell ${tone(r.change)}`}>{signed(r.change)}</td>
                  <td className={`p-4 text-right font-mono ${tone(r.changePct)}`}>{signed(r.changePct, "%")}</td>
                  <td className="p-4 text-right font-mono text-ink-2">{fmt(r.high)}</td>
                  <td className="p-4 text-right font-mono text-ink-2">{fmt(r.low)}</td>
                  <td className="p-4 text-right text-ink-3">{r.source}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      )}
    </PageShell>
  );
}
