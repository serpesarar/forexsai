"use client";

import { Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useNeuralLocale } from "@/components/neural/i18n";
import { FIELD, LoadingRows, PageShell, Panel, StateMessage } from "@/components/ui/PageShell";
import { CORE_MARKETS, useCoreQuotes, useMacroGauges } from "@/lib/api/market";
import { Change } from "@/components/ui/Change";
import { formatQuote } from "@/lib/market/format";
import { marketName } from "@/lib/market/names";

const MACRO_ROWS = [{ key: "vix", name: ["Tedirginlik endeksi (VIX)", "Fear index (VIX)"] }, { key: "dxy", name: ["Dolar endeksi (DXY)", "Dollar index (DXY)"] }] as const;

interface Row {
  id: string; name: string; href?: string;
  price: number | null; changePct: number | null; high: number | null; low: number | null;
}

function useRows(): { rows: Row[]; isLoading: boolean } {
  const { locale } = useNeuralLocale();
  const quotes = useCoreQuotes();
  const macro = useMacroGauges();
  const core: Row[] = CORE_MARKETS.map((m) => {
    const q = quotes.data?.[m.code];
    return {
      id: m.code, name: marketName(m.code, locale === "tr"), href: `/neural/${m.slug}`,
      price: q?.price ?? null, changePct: q?.changePct ?? null, high: q?.dayHigh ?? null, low: q?.dayLow ?? null,
    };
  });
  const extra: Row[] = MACRO_ROWS.map((m) => {
    const g = macro.data?.find((x) => x.key === m.key && x.status === "live");
    return { id: m.key, name: m.name[locale === "tr" ? 0 : 1], price: g?.value ?? null, changePct: null, high: null, low: null };
  });
  return { rows: [...core, ...extra], isLoading: quotes.isLoading };
}

export default function WatchlistPage() {
  const { L } = useNeuralLocale();
  const [query, setQuery] = useState("");
  const { rows, isLoading } = useRows();
  const { locale } = useNeuralLocale();
  const needle = query.trim().toLocaleLowerCase(locale);
  const visible = rows.filter((r) => `${r.id} ${r.name}`.toLocaleLowerCase(locale).includes(needle));

  return (
    <PageShell
      narrow
      title={L("Gözün üstünde", "On your radar")}
      subtitle={L("Değişimler bir önceki günün kapanışına göre.", "Changes are since the previous day's close.")}
      actions={
        <label className="relative block md:w-64">
          <span className="sr-only">{L("Piyasa ara", "Search markets")}</span>
          <Search size={20} className="absolute left-5 top-1/2 -translate-y-1/2 text-ink-2" aria-hidden />
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={L("Piyasa ara", "Search markets")} className={`${FIELD} !rounded-full !pl-[52px] placeholder:!text-ink-2`} />
        </label>
      }
    >
      {isLoading ? <LoadingRows /> : visible.length === 0 ? <StateMessage>{L("Böyle bir piyasa bulamadık.", "We couldn't find that market.")}</StateMessage> : (
        <Panel>
          <ul className="divide-y divide-line/[0.08] px-5 md:px-6">
            {visible.map((r) => (
              <li key={r.id} className="flex items-center gap-4 py-4">
                <span className="min-w-0 flex-1">
                  {r.href ? <Link href={r.href} className="text-[17px] font-semibold hover:underline hover:underline-offset-4">{r.name}</Link> : <span className="text-[17px] font-semibold">{r.name}</span>}
                  {r.low != null && r.high != null && <span className="block text-[15px] leading-6 text-ink-2">{L(`Bugün ${formatQuote(r.low)} ile ${formatQuote(r.high)} arasında`, `Between ${formatQuote(r.low)} and ${formatQuote(r.high)} today`)}</span>}
                </span>
                <span className="text-right">
                  <span className="block text-[17px] font-semibold tabular-nums">{r.price == null ? "—" : formatQuote(r.price)}</span>
                  {r.changePct != null && <Change value={r.changePct} className="text-[15px]" />}
                </span>
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </PageShell>
  );
}
