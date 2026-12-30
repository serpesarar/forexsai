import { describe, expect, it } from "vitest";
import { mergeCoreChange } from "@/lib/api/market";
import { buildLog, buildSessions, buildVotes } from "@/components/neural/liveView";
import { buildQuote } from "@/lib/api/market";
import { buildAnswer, detectSymbol } from "../answer";
import type { Bar } from "../indicators";

const L = (tr: string) => tr;
const H = 3_600_000;
const bar = (iso: string, c: number): Bar => ({ o: c, h: c + 1, l: c - 1, c, ts: Date.parse(iso) });

describe("gerçek veri kuralları", () => {
  it("yanıt vermeyen modele yön uydurulmaz", () => {
    const votes = buildVotes({ sourcesOk: 1, sourcesTotal: 15, loading: false, votes: { ml: { id: "ml", dir: "BUY", conf: 61 } } }, L);
    expect(votes.find((v) => v.id === "ml")).toMatchObject({ dir: "BUY", conf: 61 });
    expect(votes.filter((v) => v.missing)).toHaveLength(5);
  });
  it("günlük değişim önceki broker gününün MT5 kapanışına göredir", () => {
    // Broker günü 17:00 New York'ta (22:00 UTC) döner.
    const q = buildQuote("NDX.INDX", 110, [bar("2026-12-21T20:00:00Z", 100), bar("2026-12-21T23:00:00Z", 104), bar("2026-12-22T00:00:00Z", 106)]);
    expect(q.changePct).toBeCloseTo(10);
    expect(q.change).toBeCloseTo(10);
    expect(q.dayHigh).toBe(110);
  });
  it("mum yoksa değişim uydurulmaz", () => {
    expect(buildQuote("XAUUSD", 3600, [])).toMatchObject({ price: 3600, changePct: null, dayHigh: null });
  });
  it("takvim alınamadıysa bunu söyler, olay yok demez", () => {
    const now = new Date("2026-12-22T15:00:00Z");
    expect(buildSessions(null, now, true, L).summary).toContain("alınamıyor");
    const soon = [{ id: "1", title: "Core PCE", currency: "USD", timestamp: new Date(+now + H / 2).toISOString(), impact: "High", forecast: null, previous: null, affected_symbols: [] }];
    expect(buildSessions(soon, now, true, L).warning).toContain("Core PCE");
    expect(buildSessions([], now, true, L).warning).toBeUndefined();
  });
  it("kaynak yokken günlük boştur", () => {
    expect(buildLog({ sourcesOk: 0, sourcesTotal: 15, loading: false }, new Date(), L)).toEqual([]);
  });
  it("asistan yalnız eldeki veriyi söyler", () => {
    expect(detectSymbol("altın ne durumda")?.code).toBe("XAUUSD");
    expect(detectSymbol("merhaba")).toBeNull();
    const text = buildAnswer("Altın", { sourcesOk: 1, sourcesTotal: 15, loading: false, price: { value: 3598.6, text: "", changePct: null, up: true } }, L);
    expect(text).toBe("Altın: 3,598.6.");
  });
});

describe("mergeCoreChange", () => {
  const quote = { code: "NDX.INDX", price: 100, changePct: -0.77, change: -1, dayHigh: 1, dayLow: 1, lastBarTs: 1, spark: [] };
  it("ana sembolün bayat değişimini MT5 hesabıyla değiştirir, diğerlerine dokunmaz", () => {
    const out = mergeCoreChange({ "NDX.INDX": { change_pct: -1.73, up: false }, US500: { change_pct: 0.4, up: true } }, { "NDX.INDX": quote });
    expect(out["NDX.INDX"].change_pct).toBe(-0.77);
    expect(out.US500.change_pct).toBe(0.4);
  });
  it("hesaplanamıyorsa bayat değeri göstermez", () => {
    expect(mergeCoreChange({ XAUUSD: { change_pct: 0, up: true } }, {}).XAUUSD.change_pct).toBeUndefined();
  });
});
