/**
 * Borsa seansları — gerçek saatten, yaz saatine duyarlı hesap.
 * NYSE tatilleri ve yarım günleri kuraldan türetilir. Diğer borsalarda yalnız
 * yılbaşı, Paskalya ve Noel dönemi bilinir; yerel tatiller kapsam dışıdır.
 */

export type SessionId = "SYD" | "TOK" | "LON" | "NY";

interface SessionDef { id: SessionId; tz: string; open: number; close: number }

const MIN_MS = 60_000;
const DAY_MS = 86_400_000;

/** Dakika cinsinden yerel açılış/kapanış (ASX, TSE, LSE, NYSE nakit seansı). */
const SESSIONS: SessionDef[] = [
  { id: "SYD", tz: "Australia/Sydney", open: 600, close: 960 },
  { id: "TOK", tz: "Asia/Tokyo", open: 540, close: 930 },
  { id: "LON", tz: "Europe/London", open: 480, close: 990 },
  { id: "NY", tz: "America/New_York", open: 570, close: 960 },
];
const NY_HALF_DAY_CLOSE = 780;

export interface SessionState { id: SessionId; open: boolean; opensAt: Date; closesAt: Date }

interface LocalParts { y: number; m: number; d: number; minutes: number }

function localParts(at: Date, tz: string): LocalParts {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: tz, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric",
  }).formatToParts(at);
  const v = (t: string) => Number(parts.find((p) => p.type === t)?.value);
  return { y: v("year"), m: v("month"), d: v("day"), minutes: v("hour") * 60 + v("minute") };
}

/** Yerel duvar saatini gerçek ana çevirir (iki adım yaz saati geçişini de düzeltir). */
function zonedTime(dayUtc: number, minutes: number, tz: string): Date {
  const wall = dayUtc + minutes * MIN_MS;
  let guess = wall;
  for (let i = 0; i < 2; i++) {
    const p = localParts(new Date(guess), tz);
    guess += wall - (Date.UTC(p.y, p.m - 1, p.d) + p.minutes * MIN_MS);
  }
  return new Date(guess);
}

const utc = (y: number, m: number, d: number) => Date.UTC(y, m - 1, d);
const dow = (t: number) => new Date(t).getUTCDay();

function nthWeekday(y: number, m: number, weekday: number, n: number): number {
  const first = utc(y, m, 1);
  return first + (((weekday - dow(first) + 7) % 7) + (n - 1) * 7) * DAY_MS;
}

function lastMonday(y: number, m: number): number {
  const last = Date.UTC(y, m, 0);
  return last - ((dow(last) + 6) % 7) * DAY_MS;
}

function easterSunday(y: number): number {
  const a = y % 19, b = Math.floor(y / 100), c = y % 100;
  const h = (19 * a + b - Math.floor(b / 4) - Math.floor((b - Math.floor((b + 8) / 25) + 1) / 3) + 15) % 30;
  const l = (32 + 2 * (b % 4) + 2 * Math.floor(c / 4) - h - (c % 4)) % 7;
  const m = Math.floor((a + 11 * h + 22 * l) / 451);
  const n = h + l - 7 * m + 114;
  return utc(y, Math.floor(n / 31), (n % 31) + 1);
}

/** Cumartesi → cuma, pazar → pazartesi. */
function observed(t: number): number {
  return dow(t) === 6 ? t - DAY_MS : dow(t) === 0 ? t + DAY_MS : t;
}

function nyHolidays(y: number): number[] {
  const newYear = utc(y, 1, 1);
  return [
    dow(newYear) === 6 ? newYear : observed(newYear), // NYSE cumartesi yılbaşını öne çekmez
    nthWeekday(y, 1, 1, 3), nthWeekday(y, 2, 1, 3), easterSunday(y) - 2 * DAY_MS, lastMonday(y, 5),
    observed(utc(y, 6, 19)), observed(utc(y, 7, 4)), nthWeekday(y, 9, 1, 1), nthWeekday(y, 11, 4, 4), observed(utc(y, 12, 25)),
  ];
}

function isHoliday(id: SessionId, day: number): boolean {
  const y = new Date(day).getUTCFullYear();
  if (id === "NY") return nyHolidays(y).includes(day);
  if (id === "TOK") return [utc(y, 1, 1), utc(y, 1, 2), utc(y, 1, 3), utc(y, 12, 31)].includes(day);
  const easter = easterSunday(y);
  const xmas = utc(y, 12, 25);
  const boxing = utc(y, 12, 26);
  const shifted = dow(xmas) === 6 ? [xmas + 2 * DAY_MS, xmas + 3 * DAY_MS] : dow(xmas) === 0 ? [boxing + DAY_MS] : dow(boxing) === 6 ? [boxing + 2 * DAY_MS] : [];
  const newYear = utc(y, 1, 1);
  const newYearOff = dow(newYear) === 6 ? newYear + 2 * DAY_MS : dow(newYear) === 0 ? newYear + DAY_MS : newYear;
  return [newYearOff, easter - 2 * DAY_MS, easter + DAY_MS, xmas, boxing, ...shifted].includes(day);
}

function closeMinute(def: SessionDef, day: number): number {
  if (def.id !== "NY") return def.close;
  const y = new Date(day).getUTCFullYear();
  const dayBeforeJuly4 = utc(y, 7, 3);
  const half = [nthWeekday(y, 11, 4, 4) + DAY_MS, utc(y, 12, 24), dayBeforeJuly4];
  return half.includes(day) ? NY_HALF_DAY_CLOSE : def.close;
}

function sessionState(def: SessionDef, now: Date): SessionState {
  const p = localParts(now, def.tz);
  const today = utc(p.y, p.m, p.d);
  for (let i = 0; i < 12; i++) {
    const day = today + i * DAY_MS;
    if (dow(day) === 0 || dow(day) === 6 || isHoliday(def.id, day)) continue;
    const opensAt = zonedTime(day, def.open, def.tz);
    const closesAt = zonedTime(day, closeMinute(def, day), def.tz);
    if (now < closesAt) return { id: def.id, open: now >= opensAt, opensAt, closesAt };
  }
  throw new Error(`${def.id} için 12 gün içinde seans bulunamadı`);
}

export function sessionStates(now: Date): SessionState[] {
  return SESSIONS.map((s) => sessionState(s, now));
}

/** "3s 12dk" / "3h 12m" */
export function formatDuration(ms: number, tr: boolean): string {
  const total = Math.max(0, Math.ceil(ms / MIN_MS));
  const d = Math.floor(total / 1440);
  const h = Math.floor((total % 1440) / 60);
  const m = total % 60;
  const [D, H, M] = tr ? ["g", "s", "dk"] : ["d", "h", "m"];
  if (d) return `${d}${D} ${h}${H}`;
  return h ? `${h}${H} ${m}${M}` : `${m}${M}`;
}
