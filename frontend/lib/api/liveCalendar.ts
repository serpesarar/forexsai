/** Yayımlanmış gerçek ekonomik takvim (`/api/calendar/live`, bu hafta). */
import { useQuery } from "@tanstack/react-query";
import { buildApiUrl } from "./base";

const REFRESH_MS = 10 * 60_000;

export interface CalendarEvent {
  id: string;
  title: string;
  currency: string;
  /** UTC ISO zamanı. */
  timestamp: string;
  impact: "High" | "Medium" | "Low" | "Holiday" | string;
  forecast: string | null;
  previous: string | null;
  affected_symbols: string[];
}

export interface LiveCalendar {
  available: boolean;
  source: string;
  fetched_at: string | null;
  events: CalendarEvent[];
}

export async function fetchLiveCalendar(symbol?: string): Promise<LiveCalendar> {
  const query = symbol ? `?symbol=${encodeURIComponent(symbol)}` : "";
  const res = await fetch(buildApiUrl(`/api/calendar/live${query}`));
  if (!res.ok) throw new Error(`Takvim alınamadı (HTTP ${res.status})`);
  return res.json();
}

export function useLiveCalendar() {
  return useQuery<LiveCalendar>({
    queryKey: ["live-calendar"],
    queryFn: () => fetchLiveCalendar(),
    refetchInterval: REFRESH_MS,
    staleTime: REFRESH_MS,
    retry: 1,
  });
}
