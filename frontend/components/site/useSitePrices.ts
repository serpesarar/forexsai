"use client";

import { useQuery } from "@tanstack/react-query";
import { buildApiUrl } from "@/lib/api/base";
import { CORE_MARKETS } from "@/lib/api/market";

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

/** Gerçek besleme fiyatları. Alınamayan piyasa sonuçta yer almaz, yerine sayı uydurulmaz. */
export function useSitePrices() {
  return useQuery({ queryKey: ["site-prices"], queryFn: fetchPrices, refetchInterval: REFRESH_MS });
}
