import { describe, expect, it } from "vitest";
import { bucketSignals, buildSignalSegments } from "@/lib/market/signalMap";

const H = 3600;
const T0 = 1_790_002_800; // tam saat
const candles = [0, 1, 2, 3].map((i) => ({ ts: (T0 + i * H) * 1000 }));

describe("sinyal haritası", () => {
  it("eski sinyali sonraki saatlere taşımaz ve okunmamış geçmişi bilinmiyor sayar", () => {
    const segs = buildSignalSegments(candles, [{ ts: T0 + H, buy: 3, sell: 1 }], T0 + H);
    expect(segs).toEqual([
      { from: 0, to: 0, dir: "UNKNOWN" },
      { from: 1, to: 1, dir: "BUY" },
      { from: 2, to: 3, dir: "HOLD" },
    ]);
  });

  it("saat içindeki çoğunluğu alır, eşitlikte yön söylemez", () => {
    const at = (m: number, dir: string) => ({ ts: (T0 + m * 60) * 1000, dir });
    const hours = bucketSignals([at(1, "SELL"), at(20, "SELL"), at(59, "BUY"), at(61, "BUY"), at(62, "SELL"), at(5, "HOLD")]);
    expect(hours).toEqual([{ ts: T0, buy: 1, sell: 2 }, { ts: T0 + H, buy: 1, sell: 1 }]);
    expect(buildSignalSegments(candles, hours, 0).map((s) => s.dir)).toEqual(["SELL", "HOLD"]);
  });
});
