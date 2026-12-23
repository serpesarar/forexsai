import { describe, expect, it } from "vitest";
import { adx, atr, averageDailyRange, brokerDay, macdHistogram, rsi, type Bar } from "../indicators";
import { formatDuration, sessionStates, type SessionId } from "../sessions";

const H = 3_600_000;
const start = Date.parse("2026-11-02T00:00:00Z");
const series = (n: number, f: (i: number) => number): Bar[] =>
  Array.from({ length: n }, (_, i) => ({ o: f(i), h: f(i) + 1, l: f(i) - 1, c: f(i), ts: start + i * H }));
const at = (iso: string, id: SessionId) => sessionStates(new Date(iso)).find((s) => s.id === id)!;

describe("göstergeler", () => {
  it("düz artışta RSI 100, ADX yüksek, MACD pozitif", () => {
    const up = series(120, (i) => 100 + i * 0.5 + i * i * 0.002);
    expect(rsi(up)).toBe(100);
    expect(adx(up)!).toBeGreaterThan(90);
    expect(macdHistogram(up)!.value).toBeGreaterThan(0);
  });
  it("sabit fiyatta RSI 50, ADX 0, ATR mum boyu", () => {
    const flat = series(120, () => 100);
    expect(rsi(flat)).toBe(50);
    expect(adx(flat)).toBe(0);
    expect(atr(flat)!).toBeCloseTo(2, 8);
  });
  it("Wilder RSI bilinen örneği verir", () => {
    const c = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.1, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28];
    expect(rsi(c.map((x, i) => ({ o: x, h: x, l: x, c: x, ts: i })))!).toBeCloseTo(70.46, 1);
  });
  it("az veride uydurmaz", () => {
    const few = series(5, () => 1);
    expect([rsi(few), adx(few), atr(few), macdHistogram(few), averageDailyRange(few)]).toEqual([null, null, null, null, null]);
  });
  it("broker günü New York 17:00'de döner (kış ve yaz)", () => {
    expect(brokerDay(Date.parse("2026-12-22T21:00:00Z"))).toBe("2026-12-22");
    expect(brokerDay(Date.parse("2026-12-22T22:00:00Z"))).toBe("2026-12-23");
    expect(brokerDay(Date.parse("2026-07-22T21:00:00Z"))).toBe("2026-07-23");
  });
  it("ADR bugünün payını ölçer", () => {
    const r = averageDailyRange(series(24 * 10 + 6, () => 100))!;
    expect(r.adr).toBeCloseTo(2);
    expect(r.usedPct).toBeCloseTo(100);
  });
});

describe("seanslar", () => {
  it("NYSE kışın 14:30, yazın 13:30 UTC açılır", () => {
    expect(at("2026-12-22T14:29:00Z", "NY").open).toBe(false);
    expect(at("2026-12-22T14:30:00Z", "NY").open).toBe(true);
    expect(at("2026-07-22T13:30:00Z", "NY").open).toBe(true);
  });
  it("24 Aralık yarım gün, 25 Aralık kapalı", () => {
    expect(at("2026-12-24T15:00:00Z", "NY").closesAt.toISOString()).toBe("2026-12-24T18:00:00.000Z");
    expect(at("2026-12-25T15:00:00Z", "NY").opensAt.toISOString()).toBe("2026-12-28T14:30:00.000Z");
    expect(at("2026-12-28T10:00:00Z", "LON").open).toBe(false); // Boxing Day telafisi
  });
  it("Kutsal Cuma ve hafta sonu kapalı", () => {
    expect(at("2027-03-26T15:00:00Z", "NY").open).toBe(false);
    expect(at("2026-12-20T15:00:00Z", "NY").opensAt.toISOString()).toBe("2026-12-21T14:30:00.000Z");
  });
  it("Sidney yerel günü UTC gününden farklıyken doğru açılır", () => {
    expect(at("2026-12-21T23:00:00Z", "SYD").open).toBe(true);
  });
  it("süre metni", () => {
    expect(formatDuration(192 * 60_000, true)).toBe("3s 12dk");
    expect(formatDuration(26 * H, false)).toBe("1d 2h");
  });
});
