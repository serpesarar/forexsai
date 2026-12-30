import { describe, expect, it } from "vitest";
import { facing, project, range, read, SampleMarket, seedCandles, type Camera } from "@/components/welcome/market3d";

const rand = () => 0.5;
const cam: Camera = { yaw: 0, pitch: 0, distance: 10, focal: 100, cx: 50, cy: 80 };

describe("market3d", () => {
  it("mum süresi dolunca kapanır, yenisi kapanıştan açılır, sayı sabit kalır", () => {
    const m = new SampleMarket(20, rand, 1);
    expect(m.step(0.5)).toBe(false);
    expect(m.step(0.6)).toBe(true);
    expect(m.candles).toHaveLength(20);
    expect(m.live.o).toBe(m.candles[19].c);
  });

  it("dokunuş fiyatı istenen yöne iter ve etkisi söner", () => {
    const m = new SampleMarket(20, rand, 99);
    const before = m.live.c;
    m.nudge(1);
    for (let i = 0; i < 200; i++) m.step(0.05);
    expect(m.live.c).toBeGreaterThan(before);
    const settled = m.live.c;
    m.step(0.05);
    expect(m.live.c).toBeCloseTo(settled, 3);
  });

  it("uzaktaki küçülür, yukarı ekranda yukarıdır", () => {
    expect(project(cam, 1, 1, 0).slice(0, 2)).toEqual([60, 70]);
    expect(project(cam, 1, 0, 10)[0]).toBe(55);
    expect(facing([0, 0, 1], [1, 0, 1], [1, 1, 1])).toBe(true);
    expect(facing([1, 0, 1], [0, 0, 1], [0, 1, 1])).toBe(false);
  });

  it("aralık bütün fitilleri kapsar, eğilim okunur", () => {
    const candles = seedCandles(30, rand);
    const [lo, hi] = range(candles);
    expect(candles.every((c) => c.l > lo && c.h < hi)).toBe(true);
    const rising = Array.from({ length: 20 }, (_, i) => ({ o: i, c: i + 1, h: i + 1, l: i }));
    expect(read(rising)).toMatchObject({ up: true, trend: "up" });
  });
});
