// @ts-nocheck
/** Kırılım Radarı: yarış çizgileri dedektörün giriş/ATR/oranlarından gelir, geçilmiş sınıra tahmin üretilmez. */
import { afterEach, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nProvider } from "@/lib/i18n";
import BreakoutRadarPanel from "../components/neural/BreakoutRadarPanel";

const candles = Array.from({ length: 40 }, (_, i) => ({ t: 1_790_000_000 + i * 300, o: 3600, h: 3603, l: 3598, c: 3601 }));
const assessed = {
  status: "assessed", symbol: "XAUUSD", candles,
  levels: { price: 3601, atr: 4, resistances: [], supports: [], channel: { upper: 3600, lower: 3580, slope_atr_per_bar: 0.05 } },
  breakout: { direction: "up", level_kind: "resistance", level_price: 3599.9, bars_ago: 1, touches: 3, bar_offset_from_end: 1 },
  fake_probability: 61, genuine_probability: 39, base_fake_rate: 61, matched_rules: [],
  detector: { call: "fake", stage: "confirm_bar", p_fake: 72 }, detector_verified: false,
  race: { entry: 3602.5, atr: 3.9, target: 3605.4, stop: 3598.6, tp_atr: 0.75, sl_atr: 1, state: "open" },
  pre_forecast: {
    up: { level_kind: "channel_upper", level_price: 3600, already_beyond: true },
    down: { level_kind: "channel_lower", level_price: 3580, distance_points: 21, distance_atr: 5.2, distance_pct: 0.58, fake_probability: 61, genuine_probability: 39 },
  },
};

afterEach(() => vi.unstubAllGlobals());

it("dedektörün kendi yarış seviyelerini çizer, ölçülmemiş isabet ve geçilmiş sınır tahmini yazmaz", async () => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => ({
    ok: true, json: async () => (String(url).includes("/fakeout/assess") ? assessed : {}),
  })));
  const { container } = render(<I18nProvider><BreakoutRadarPanel symbol="XAUUSD" /></I18nProvider>);
  expect(await screen.findByText(/Price broke upwards|Fiyat yukarı kırdı/)).toBeTruthy();
  const text = container.textContent ?? "";
  expect(text).toMatch(/3[.,]605/);
  expect(text).toMatch(/3[.,]598|3[.,]599/);
  expect(text).toMatch(/çoktan geçti|already past/);
  expect(text).toMatch(/temkinli oku|with caution/);
  expect(text).not.toMatch(/%(70|83) tuttu|right (70|83)%/);
  expect(text).not.toContain("NaN");
});
