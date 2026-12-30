/** Gri gergedan: saati belli, etkisi yüksek, yaklaşan açıklama. Yalnız yayımlanmış takvimden gelir, yorum katmaz. */
import { useEffect, useState } from "react";
import { useLiveCalendar, type CalendarEvent } from "@/lib/api/liveCalendar";

const HOUR = 3_600_000;
/** Ana ekranda bu kadar kala görünür; daha erkeni takvimin işi */
export const RHINO_WINDOW_MS = 6 * HOUR;
export const RHINO_WEEK_MS = 7 * 24 * HOUR;

export function nextGrayRhino(events: CalendarEvent[] | undefined, now: number, within = RHINO_WINDOW_MS): CalendarEvent | null {
  let next: CalendarEvent | null = null;
  for (const e of events ?? []) {
    const left = Date.parse(e.timestamp) - now;
    if (e.impact !== "High" || !(left > 0 && left <= within)) continue;
    if (!next || Date.parse(e.timestamp) < Date.parse(next.timestamp)) next = e;
  }
  return next;
}

/** Kalan süre, günlük dilde: "1 saat 20 dakika" · "1 h 20 min" */
export function waitText(ms: number, tr: boolean): string {
  const total = Math.max(1, Math.round(ms / 60_000));
  const d = Math.floor(total / 1440);
  const h = Math.floor(total / 60);
  if (d) return tr ? `${d} gün` : d === 1 ? "1 day" : `${d} days`;
  if (h) return tr ? `${h} saat ${total % 60} dakika` : `${h} h ${total % 60} min`;
  return tr ? `${total} dakika` : `${total} min`;
}

/** Yaklaşan açıklama ve ne kadar kaldığı; yoksa ya da takvime ulaşılamıyorsa null. */
export function useGrayRhino(tr: boolean, within = RHINO_WINDOW_MS): { title: string; left: string } | null {
  const { data } = useLiveCalendar();
  const [now, setNow] = useState<number | null>(null);
  useEffect(() => {
    setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(timer);
  }, []);
  const event = now !== null && data?.available ? nextGrayRhino(data.events, now, within) : null;
  if (!event || now === null) return null;
  const wait = waitText(Date.parse(event.timestamp) - now, tr);
  return { title: event.title, left: tr ? `${wait} sonra` : `in ${wait}` };
}
