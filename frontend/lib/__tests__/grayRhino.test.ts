import { describe, expect, it } from "vitest";
import type { CalendarEvent } from "@/lib/api/liveCalendar";
import { nextGrayRhino, waitText } from "@/lib/market/grayRhino";

const NOW = Date.parse("2026-12-30T12:00:00Z");
const event = (id: string, minutes: number, impact = "High"): CalendarEvent => ({
  id, title: id, currency: "USD", impact, timestamp: new Date(NOW + minutes * 60_000).toISOString(), forecast: null, previous: null, affected_symbols: [],
});

describe("gri gergedan", () => {
  it("en yakın yüksek etkili açıklamayı seçer", () => {
    expect(nextGrayRhino([event("geç", 200), event("yakın", 40), event("orta", 10, "Medium")], NOW)?.id).toBe("yakın");
  });
  it("geçmişi, pencere dışını ve boş takvimi göstermez", () => {
    expect(nextGrayRhino([event("geçti", -1), event("uzak", 361)], NOW)).toBeNull();
    expect(nextGrayRhino(undefined, NOW)).toBeNull();
  });
  it("kalan süreyi günlük dilde yazar", () => {
    expect(waitText(80 * 60_000, true)).toBe("1 saat 20 dakika");
    expect(waitText(26 * 3_600_000, false)).toBe("1 day");
  });
});
