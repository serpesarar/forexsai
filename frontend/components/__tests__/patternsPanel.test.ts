import { describe, expect, it } from "vitest";
import { mapLivePatterns } from "@/components/neural/PatternsPanel";
import type { LivePatternRaw } from "@/lib/api/neural";

const TF = 4 * 3600;
const T0 = 1_790_000_000;
const candles = Array.from({ length: 60 }, (_, i) => ({ o: 100, h: 101, l: 99, c: 100, ts: (T0 + i * TF) * 1000 }));
const tr = (a: string) => a;
const at = (i: number, price: number) => ({ index: i + 7, price, time: T0 + i * TF }); // index bilerek kaymış

const base: LivePatternRaw = {
  name: "Double Top", nameTr: "Çift Tepe", category: "classic", signal: "bearish", status: "FORMING",
  confidence: 72, timeframe: "4H", points: { A: at(30, 105), B: at(45, 105) },
  lifecycle: "awaiting_breakout", breakoutLevel: 97, targetPrice: 89, stopLoss: 106,
};

describe("mapLivePatterns", () => {
  it("kırılmamış formasyonu tamamlandı göstermez, uyumu ayrı taşır", () => {
    const [p] = mapLivePatterns([base], candles, 100);
    expect(p.status(tr)).toBe("KIRILIM BEKLENİYOR");
    expect([p.fit, p.priceLabel(tr), p.targetPrice, p.isProjection]).toEqual([72, "KIRILIM SEVİYESİ", "97.00", false]);
    expect(p.pivots.map((v) => v.i)).toEqual([3, 18]); // zamana göre hizalandı
  });

  it("bozulmayı sunucunun kapanış kararından alır, anlık fiyattan değil", () => {
    expect(mapLivePatterns([base], candles, 107)[0].broken).toBe(false);
    expect(mapLivePatterns([{ ...base, lifecycle: "stopped" }], candles, 100)[0].broken).toBe(true);
  });

  it("beklenen D'yi zamanla ileri yerleştirir ve gerçek PRZ sınırlarını kullanır", () => {
    const forming: LivePatternRaw = {
      ...base, name: "Gartley", nameTr: "Gartley", category: "harmonic", signal: "bullish", lifecycle: "awaiting_d",
      points: { X: at(10, 90), A: at(20, 110), B: at(30, 98), C: at(50, 105), D: at(65, 94) },
      projected: { price: 94, time: T0 + 65 * TF }, prz: { low: 93, high: 95 }, invalidation: 92,
      breakoutLevel: undefined, targetPrice: undefined, ratios: { ab: 0.6, bc: 0.58, cd: 0, xd: 0.786 },
    };
    const [p] = mapLivePatterns([forming], candles, 100);
    expect(p.projected.i).toBe(65 - 7);
    expect([p.przLow, p.przHigh, p.isProjection]).toEqual([93, 95, true]);
    expect(p.pivots).toHaveLength(4);
    expect(p.ratios.at(-1)?.label).toBe("D≈0.79·XA");
  });

  it("geçerli olanları önce, sonuçlananları en çok iki tane gösterir", () => {
    const done = { ...base, lifecycle: "expired" as const };
    expect(mapLivePatterns([done, done, done, base], candles, 100).map((p) => p.state))
      .toEqual(["awaiting_breakout", "expired", "expired"]);
  });
});
