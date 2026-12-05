import React from "react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { AetherChartStudio } from "../AetherChartStudio";
import {
  computeATR,
  computeEMA,
  computeRegressionChannel,
  computeVolumeProfile,
  computeVWAP,
  hydrateChartModel,
} from "../chartMath";
import type { AetherCandle } from "../types";

vi.mock("@/lib/api", () => ({
  fetcher: vi.fn().mockRejectedValue(new Error("offline preview")),
}));

class MockResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}

describe("AetherChartStudio Space Black Matte & Time Machine v3", () => {
  beforeEach(() => {
    vi.stubGlobal("ResizeObserver", MockResizeObserver);
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    localStorage.clear();
  });

  const renderStudio = () => {
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    return render(
      <QueryClientProvider client={qc}>
        <AetherChartStudio />
      </QueryClientProvider>
    );
  };

  it("renders Space Black Matte (#111113) shell with right news sidebar open by default", () => {
    const { container } = renderStudio();
    const shell = container.firstElementChild as HTMLElement;
    expect(shell.className).toContain("bg-[#111113]");
    expect(screen.getAllByText("NDX").length).toBeGreaterThan(0);
    expect(screen.getByText("SMC Pro")).toBeTruthy();

    const newsSidebar = screen.getByTestId("aether-news-sidebar");
    expect(newsSidebar).toBeTruthy();
    expect(newsSidebar.className).toContain("bg-[#17171A]");
  });

  it("toggles Focus Mode (F) and restores right news sidebar cleanly", () => {
    renderStudio();
    expect(screen.queryByTestId("aether-news-sidebar")).toBeTruthy();

    fireEvent.keyDown(window, { key: "f" });
    expect(screen.queryByTestId("aether-news-sidebar")).toBeNull();

    fireEvent.keyDown(window, { key: "f" });
    expect(screen.queryByTestId("aether-news-sidebar")).toBeTruthy();
  });

  it("verifies all major toolbar, preset, layer, profile, theme, language and alert buttons work cleanly", () => {
    const { container } = renderStudio();

    // 1) Symbol & timeframe buttons
    fireEvent.click(screen.getByRole("button", { name: "DAX" }));
    fireEvent.click(screen.getByRole("button", { name: "4h" }));
    expect(screen.getByText(/GDAXI\.INDX · 4H/i)).toBeTruthy();

    // 2) Language toggle (EN -> TR) so we verify both languages work
    fireEvent.click(screen.getByRole("button", { name: "EN" }));
    expect(screen.getByRole("button", { name: "TR" })).toBeTruthy();

    // 3) Chart type button (in Turkish now)
    fireEvent.click(screen.getByRole("button", { name: "Alan" }));

    // 4) Split mode cycle: Single -> MTF -> Cross -> Single
    fireEvent.click(screen.getByRole("button", { name: /Tek Grafik/i }));
    expect(screen.getByRole("button", { name: /MTF Böl/i })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /MTF Böl/i }));
    expect(screen.getByRole("button", { name: /Çapraz/i })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Çapraz/i }));
    expect(screen.getByRole("button", { name: /Tek Grafik/i })).toBeTruthy();

    // 5) Alert mode + verify Zoom Reset button does NOT leak mousedown into Alert Modal
    fireEvent.click(screen.getByTitle("Alarm Kur"));
    expect(screen.getByText(/Fiyat alarmı kurmak için grafikte/i)).toBeTruthy();
    fireEvent.mouseDown(screen.getByRole("button", { name: "Sıfırla" }));
    fireEvent.click(screen.getByRole("button", { name: "Sıfırla" }));
    expect(screen.queryByText(/Fiyat Alarmı Oluştur/i)).toBeNull();
    fireEvent.click(screen.getByTitle("Alarm Kur")); // turn off alert mode

    // 6) Presets & Clear all
    fireEvent.click(screen.getByRole("button", { name: "Harmonik Lab" }));
    fireEvent.click(screen.getByRole("button", { name: "Tam Kesişim" }));
    expect(screen.getByText("11/11")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Temizle" }));
    expect(screen.getByText("0/11")).toBeTruthy();

    // 7) Individual layer toggle (Trend Kanalı)
    fireEvent.click(screen.getByText("Trend Kanalı"));
    expect(screen.getByText("1/11")).toBeTruthy();

    // 8) Save profile via Enter key
    const profInput = screen.getByPlaceholderText("Profil adı...");
    fireEvent.change(profInput, { target: { value: "Benim Kurulum" } });
    fireEvent.keyDown(profInput, { key: "Enter" });
    expect(screen.getByText("Benim Kurulum")).toBeTruthy();

    // 9) Theme toggle Space Black Matte <-> Paper Matte Light + persistence
    fireEvent.click(screen.getByTitle("Paper Mat Açık"));
    const shell = container.firstElementChild as HTMLElement;
    expect(shell.className).toContain("bg-[#F5F5F7]");
    const savedPrefs = JSON.parse(localStorage.getItem("forexsai_aether_prefs_v1") || "{}");
    expect(savedPrefs.theme).toBe("light");
  });

  it("hydrates v3 Time Machine dual-cone bands and volatility regime from backend payload", () => {
    const mockBundle: any = {
      symbol: "NDX.INDX",
      timeframe: "5m",
      candles: [],
      time_machine: {
        band: {
          p5: 20900,
          p25: 21050,
          p50: 21100,
          p75: 21150,
          p95: 21300,
          bands: [
            [21100, 21100, 21100, 21100, 21100],
            [20900, 21050, 21100, 21150, 21300],
          ],
          vol_regime: {
            multiplier: 1.38,
            slow_multiplier: 1.12,
            label: "elevated",
            label_tr: "Hareketli",
            label_en: "Elevated",
          },
        },
      },
    };
    const model = hydrateChartModel("NDX.INDX", "5m", mockBundle);
    expect(model.timeMachine?.p05).toBe(20900);
    expect(model.timeMachine?.p95).toBe(21300);
    expect(model.timeMachine?.bands?.length).toBe(2);
    expect(model.timeMachine?.volRegime?.multiplier).toBe(1.38);
    expect(model.timeMachine?.volRegime?.labelTr).toBe("Hareketli");
    expect(model.timeMachine?.volRegime?.labelEn).toBe("Elevated");
  });

  it("enforces institutional chartMath invariants: UTC daily VWAP, outlier-resistant ±2σ channel, Wilder ATR, CME 70% profile", () => {
    const day0 = Date.UTC(2026, 11, 1, 22, 0, 0);
    const candles: AetherCandle[] = [];
    for (let i = 0; i < 60; i++) {
      const base = 100 + i * 0.5;
      candles.push({
        timestamp: day0 + i * 3600_000,
        open: base - 0.2,
        high: base + 1.0,
        low: base - 1.0,
        close: base + 0.2,
        volume: 1000,
      });
    }

    // 1) UTC daily session VWAP resets at 00:00 UTC (index 2 is 00:00 UTC next day)
    const vwapDaily = computeVWAP(candles, true);
    const tpDayStart = (candles[2].high + candles[2].low + candles[2].close) / 3;
    expect(Math.abs(vwapDaily[2] - tpDayStart)).toBeLessThan(1e-6);

    // 2) SMA-seeded EMA starts smoothly and tracks trend
    const ema20 = computeEMA(candles, 20);
    expect(ema20.length).toBe(60);
    expect(ema20[59]).toBeGreaterThan(ema20[0]);

    // 3) Wilder ATR matches constant 2.0 bar range accurately
    const atr = computeATR(candles, 14);
    expect(atr).toBeGreaterThan(1.8);
    expect(atr).toBeLessThan(2.5);

    // 4) Outlier-resistant ±2σ regression channel:
    //    - Must NOT collapse to 0 on a laser-straight linear trend (hugs candle half-range > 0.9)
    //    - Adding ONE +50pt flash wick does NOT blow up channel width
    const cleanCh = computeRegressionChannel(candles, 60)!;
    const spiked = candles.map((c, idx) => (idx === 30 ? { ...c, high: c.high + 50 } : c));
    const spikedCh = computeRegressionChannel(spiked, 60)!;
    expect(cleanCh.dev).toBeGreaterThan(0.9);
    expect(spikedCh.dev).toBeLessThan(cleanCh.dev * 1.15);
    expect(cleanCh.r2).toBeGreaterThan(0.95);

    // 5) Range-distributed CME 70% Volume Profile has val <= poc <= vah and real spread
    const prof = computeVolumeProfile(candles, 28)!;
    expect(prof.val).toBeLessThanOrEqual(prof.poc);
    expect(prof.poc).toBeLessThanOrEqual(prof.vah);
    expect(prof.bins.filter((v) => v > 0).length).toBeGreaterThanOrEqual(15);
  });
});
