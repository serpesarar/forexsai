"use client";

import { useQuery } from "@tanstack/react-query";
import { buildApiUrl } from "@/lib/api/base";
import { CORE_MARKETS } from "@/lib/api/market";
import { useI18n } from "@/lib/i18n";
import { useSiteCopy } from "@/lib/site";

const REFRESH_MS = 60_000;
/** `/api/prices` anahtarı ↔ panel sembolü. */
const PRICE_KEYS: Record<string, string> = { "NDX.INDX": "NDX", "GDAXI.INDX": "DAX", XAUUSD: "XAUUSD", "USOIL.FOREX": "USOIL" };

async function fetchPrices(): Promise<Record<string, number>> {
  const res = await fetch(buildApiUrl("/api/prices"));
  if (!res.ok) throw new Error(`/api/prices HTTP ${res.status}`);
  const rows: Record<string, { price: number | null; available: boolean }> = (await res.json())?.data ?? {};
  const known = CORE_MARKETS.map(({ code }) => [code, rows[PRICE_KEYS[code]]] as const);
  return Object.fromEntries(known.flatMap(([code, row]) => (row?.available && row.price ? [[code, row.price]] : [])));
}

/** Gerçek besleme fiyatları. Hiçbiri alınamazsa şerit hiç görünmez, yerine sayı uydurulmaz. */
export function LivePrices() {
  const { locale } = useI18n();
  const { home } = useSiteCopy();
  const { data, isPending } = useQuery({ queryKey: ["site-prices"], queryFn: fetchPrices, refetchInterval: REFRESH_MS });
  if (!isPending && (!data || Object.keys(data).length === 0)) return null;
  const format = (v: number) => v.toLocaleString(locale === "tr" ? "tr-TR" : "en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  return (
    <section aria-label={home.pricesLabel} className="bg-well">
      <dl className="mx-auto grid max-w-6xl grid-cols-2 px-5 md:grid-cols-4 md:px-8">
        {CORE_MARKETS.map(({ code, name }) => {
          const price = data?.[code];
          return (
            <div key={code} className="py-7 pr-4">
              <dt className="text-[15px] text-ink-2">{name[locale === "tr" ? 0 : 1]}</dt>
              <dd className="mt-1 flex min-h-9 items-center tabular-nums">
                {isPending ? (
                  <span className="h-5 w-24 animate-pulse rounded bg-raised motion-reduce:animate-none" />
                ) : price ? (
                  <span className="font-display text-[26px] font-semibold text-ink">{format(price)}</span>
                ) : (
                  <span className="text-[14px] text-ink-2">{home.pricesUnavailable}</span>
                )}
              </dd>
            </div>
          );
        })}
      </dl>
    </section>
  );
}
