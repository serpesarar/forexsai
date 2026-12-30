import { beforeEach, describe, expect, it, vi } from "vitest";
import { getLiveMinutes, getLiveQuote, pushLivePrice, resetLivePrices, subscribeLivePrice } from "../livePrices";
import { buildLiveBars } from "@/components/aether/liveLayer";

const H = 3_600_000;
const M = 60_000;
const T = 1_798_646_400_000 - (1_798_646_400_000 % H);
const last = { timestamp: T, open: 100, high: 102, low: 99, close: 101, volume: 5 };

describe("anlık fiyat deposu", () => {
  beforeEach(resetLivePrices);

  it("eski damgalı fiyat yenisini geriye çekemez, bozuk fiyat alınmaz", () => {
    expect(pushLivePrice("X", 101, T + 5000)).toBe(true);
    expect(pushLivePrice("X", 99, T)).toBe(false);
    expect(pushLivePrice("X", NaN, T + 9000)).toBe(false);
    expect(getLiveQuote("X")?.price).toBe(101);
  });

  it("dakika sınırına damgalanan kapanış ait olduğu dakikaya yazılır", () => {
    pushLivePrice("X", 101, T + M);
    expect(getLiveMinutes("X")[0].ts).toBe(T);
  });

  it("yalnız kendi piyasasını dinleyene haber verir", () => {
    const fn = vi.fn();
    const off = subscribeLivePrice("X", fn);
    pushLivePrice("Y", 5, T + 1);
    pushLivePrice("X", 5, T + 1);
    off();
    pushLivePrice("X", 6, T + 2);
    expect(fn).toHaveBeenCalledTimes(1);
  });
});

describe("oluşan mum", () => {
  const minute = (ts: number, open: number, high: number, low: number, close: number) => ({ ts, open, high, low, close });

  it("sunucunun başlangıcına anlık fiyatı ekler, içerilen dakikayı iki kez saymaz", () => {
    const seed = [{ timestamp: T + H, open: 101, high: 104, low: 100, close: 103, volume: 2, through: T + H + 2 * M }];
    const live = buildLiveBars(last, H, seed, [minute(T + H, 0.5, 200, 0.5, 1), minute(T + H + 2 * M, 103, 105, 102.5, 104.5)], 104.6, T + H + 2 * M + 900);
    expect(live).toEqual({ replacesLast: false, bars: [{ timestamp: T + H, open: 101, high: 105, low: 100, close: 104.6, volume: 2 }] });
  });

  it("sunucu yeni mumu vermeden saat dönerse yeni mumu kendisi açar", () => {
    const seed = [{ timestamp: T + H, open: 101, high: 104, low: 100, close: 103, volume: 2, through: T + 2 * H }];
    const live = buildLiveBars(last, H, seed, [minute(T + 2 * H, 103.2, 103.5, 103, 103.4)], 103.4, T + 2 * H + 500);
    expect(live?.bars.map((b) => [b.timestamp, b.open])).toEqual([[T + H, 101], [T + 2 * H, 103.2]]);
  });

  it("son mum hâlâ açıksa onun yerine geçer", () => {
    const live = buildLiveBars(last, H, [], [minute(T + M, 101, 103, 101, 103)], 103, T + M + 500);
    expect(live).toEqual({ replacesLast: true, bars: [{ ...last, high: 103, close: 103 }] });
  });

  it("başka kaynaktan gelmiş uzak fiyatı kullanmaz", () => {
    expect(buildLiveBars(last, H, [], [], 150, T + H + 1)).toBeNull();
  });
});
