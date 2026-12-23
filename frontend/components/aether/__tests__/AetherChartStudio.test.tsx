import React from "react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { useI18nStore } from "@/lib/i18n/store";
import { useMobileStore } from "@/lib/mobile/mobileStore";
import { AetherChartStudio } from "../AetherChartStudio";
import {
  computeATR,
  computeEMA,
  computeHistoricalMacroSr,
  computeRegressionChannel,
  computeVolumeProfile,
  computeVWAP,
  formatTimestamp,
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
    useI18nStore.setState({ locale: "en" });
  });

  const renderStudio = () => {
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    return render(
      <QueryClientProvider client={qc}>
        <AetherChartStudio />
      </QueryClientProvider>,
    );
  };

  it("renders 2026 Liquid Glass Space Graphite shell with importance-tiered layer ribbon and zero permanent sidebars", () => {
    const { container } = renderStudio();
    const shell = container.firstElementChild as HTMLElement;
    expect(shell.className).toContain("bg-canvas");
    expect(screen.getAllByText("NDX").length).toBeGreaterThan(0);
    // All 12 chart layers are immediately accessible in the top glass ribbon with importance tiers
    expect(screen.getAllByRole("switch")).toHaveLength(12);
    expect(container.querySelectorAll('[data-tier="critical"]').length).toBeGreaterThanOrEqual(4);
    expect(container.querySelectorAll('[data-tier="high"]').length).toBeGreaterThanOrEqual(4);
    expect(container.querySelectorAll('[data-tier="context"]').length).toBeGreaterThanOrEqual(4);
    // Floating News Radar starts closed for 100% full-width chart, then opens on click
    expect(screen.queryByTestId("aether-news-sidebar")).toBeNull();
    fireEvent.click(screen.getByTitle("News"));
    const newsSidebar = screen.getByTestId("aether-news-sidebar");
    expect(newsSidebar).toBeTruthy();
    expect(newsSidebar).toHaveAttribute("data-mode", "dark");
  });

  it("never shows generated placeholder candles as prices when market data is missing", async () => {
    renderStudio();
    expect(screen.getByTestId("chart-data-veil")).toHaveTextContent("Loading market data");
    expect(screen.getAllByText("—").length).toBeGreaterThan(0);
    expect(await screen.findByRole("button", { name: "Try again" })).toBeTruthy();
  });

  it("fits every loaded bar and keeps the original viewport and floating news panel state on return", () => {
    renderStudio();
    fireEvent.click(screen.getByTitle("News"));
    const original = screen.getByRole("slider");
    const sidebar = screen.getByTestId("aether-news-sidebar");
    fireEvent.click(screen.getByTitle("Zoom in"));
    const before = original.getAttribute("aria-valuetext");
    fireEvent.click(screen.getByRole("button", { name: "Panorama" }));
    const dialog = screen.getByRole("dialog", { name: "Panorama" });
    const wide = within(dialog);
    expect(dialog).toHaveAttribute("data-ratio", "32:9");
    expect(document.body.style.overflow).toBe("hidden");
    const timeline = wide.getByRole("slider");
    expect(timeline).toHaveAttribute("aria-valuenow", "0");
    expect(timeline.querySelector("div")).toHaveStyle({ width: "100%" });
    const layers = wide.getByRole("button", { name: "Selected layers" });
    expect(layers).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(layers);
    expect(layers).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(wide.getByRole("button", { name: "21:9" }));
    expect(dialog).toHaveAttribute("data-ratio", "21:9");
    fireEvent.click(wide.getByRole("button", { name: "Fill" }));
    expect(dialog).toHaveAttribute("data-ratio", "fill");
    fireEvent.click(wide.getByTitle("Zoom in"));
    expect(timeline).not.toHaveAttribute("aria-valuenow", "0");
    fireEvent.click(wide.getByRole("button", { name: "Fit all bars" }));
    expect(timeline).toHaveAttribute("aria-valuenow", "0");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("slider")).toHaveAttribute("aria-valuetext", before);
    expect(document.body.style.overflow).not.toBe("hidden");
    expect(screen.getByTestId("aether-news-sidebar")).toBe(sidebar);
  });

  it("protects text input and supports an independent panoramic style in the embedded studio", () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <AetherChartStudio embedded />
      </QueryClientProvider>,
    );
    // Open Modes popover to access saved profile input
    fireEvent.click(screen.getByRole("button", { name: /Modes/i }));
    fireEvent.keyDown(screen.getByPlaceholderText("Profile name..."), { key: "p" });
    expect(screen.queryByRole("dialog", { name: "Panorama" })).toBeNull();
    fireEvent.keyDown(window, { key: "Escape" });
    fireEvent.keyDown(window, { key: "p" });
    const wide = within(screen.getByRole("dialog", { name: "Panorama" }));
    fireEvent.click(wide.getByRole("button", { name: "CHART STYLE" }));
    fireEvent.click(wide.getByRole("button", { name: "Line" }));
    expect(wide.getByLabelText(/NDX .* Line/)).toBeTruthy();
    fireEvent.click(wide.getByRole("button", { name: "Exit panorama" }));
    expect(screen.getByLabelText(/NDX .* Candles/)).toBeTruthy();
  });

  it("toggles Focus Mode (F) to hide and restore the top layer ribbon cleanly", () => {
    renderStudio();
    expect(screen.getAllByRole("switch")).toHaveLength(12);

    fireEvent.keyDown(window, { key: "f" });
    expect(screen.queryAllByRole("switch")).toHaveLength(0);

    fireEvent.keyDown(window, { key: "f" });
    expect(screen.getAllByRole("switch")).toHaveLength(12);
  });

  it("verifies all major toolbar, preset, layer, profile, theme, language and alert buttons work cleanly", () => {
    const { container } = renderStudio();

    // 1) Dynamic Island Markets picker + timeframe buttons
    fireEvent.click(screen.getByRole("button", { name: /NDX · Markets/i }));
    fireEvent.click(screen.getByRole("button", { name: /DAX/i }));
    fireEvent.click(screen.getAllByRole("button", { name: "4h" })[0]);
    expect(screen.getByText(/GDAXI\.INDX · 4H/i)).toBeTruthy();

    // 2) Language toggle (EN -> TR) so we verify both languages work
    fireEvent.click(screen.getByRole("button", { name: "EN" }));
    expect(screen.getByRole("button", { name: "TR" })).toBeTruthy();

    // 3) Chart type button (in Turkish now)
    fireEvent.click(screen.getAllByRole("button", { name: "GRAFİK TİPİ" })[0]);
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

    // 6) Presets & Clear all via floating Modes popover
    fireEvent.click(screen.getByRole("button", { name: /Modlar/i }));
    fireEvent.click(screen.getByRole("button", { name: "Tam Kesişim" }));
    expect(screen.getByText("12/12")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Modlar/i }));
    fireEvent.click(screen.getByRole("button", { name: "Temizle" }));
    expect(screen.getByText("0/12")).toBeTruthy();

    // 7) Individual layer toggle directly in Top Glass Ribbon (Trend Kanalı)
    fireEvent.click(screen.getByRole("switch", { name: "Trend Kanalı" }));
    expect(screen.getByText("1/12")).toBeTruthy();

    // 8) Save profile via Enter key inside Modes popover
    fireEvent.click(screen.getByRole("button", { name: /Modlar/i }));
    const profInput = screen.getByPlaceholderText("Profil adı...");
    fireEvent.change(profInput, { target: { value: "Benim Kurulum" } });
    fireEvent.keyDown(profInput, { key: "Enter" });
    expect(screen.getByText("Benim Kurulum")).toBeTruthy();
    fireEvent.keyDown(window, { key: "Escape" });

    // 9) Theme toggle Midnight Sapphire <-> Apple Porcelain Light + persistence
    fireEvent.click(screen.getByTitle("Paper Mat Açık"));
    const shell = container.firstElementChild as HTMLElement;
    expect(shell.className).toContain("bg-[#F7F7F9]");
    const savedPrefs = JSON.parse(localStorage.getItem("forexsai_aether_prefs_v1") || "{}");
    expect(savedPrefs.theme).toBe("light");
    fireEvent.click(screen.getByTitle("Haberler"));
    expect(screen.getByTestId("aether-news-sidebar")).toHaveAttribute("data-mode", "light");
  });

  it("isolates one layer from the Modes popover and restores the saved selection with Escape", () => {
    renderStudio();
    const key = "forexsai_aether_prefs_v1";
    const before = localStorage.getItem(key);
    fireEvent.click(screen.getByRole("button", { name: /Modes/i }));
    fireEvent.click(screen.getByRole("button", { name: "Show only · Trend Channel" }));
    expect(screen.getByText(/Trend Channel · Restore/)).toBeTruthy();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByText(/Trend Channel · Restore/)).toBeNull();
    expect(localStorage.getItem(key)).toBe(before);
    expect(screen.getByRole("switch", { name: "Trend Channel" })).toHaveAttribute("aria-checked", "false");
  });

  it("shares selected overlays between floating Levels panel and the top layer ribbon", () => {
    renderStudio();
    fireEvent.click(screen.getByTitle("News"));
    fireEvent.click(screen.getByRole("button", { name: "Levels" }));
    const toggle = screen.getByRole("button", { name: "EMA / VWAP + ATR" });
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(toggle);
    expect(screen.getByRole("switch", { name: "EMA / VWAP + ATR" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText("10/12")).toBeTruthy();
  });

  it("moves the overview with the keyboard and resets without triggering alerts", () => {
    renderStudio();
    const range = screen.getByRole("slider");
    const initial = range.getAttribute("aria-valuenow");
    fireEvent.keyDown(range, { key: "Home" });
    expect(range).toHaveAttribute("aria-valuenow", "0");
    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(range).toHaveAttribute("aria-valuenow", initial);
  });

  it("shows timeframes and a layer sheet on mobile while floating News sheet dismisses cleanly with Escape", () => {
    const width = window.innerWidth;
    try {
      window.innerWidth = 390;
      renderStudio();
      // Phones show every timeframe up front; layers live in one bottom sheet instead of a cramped ribbon
      const bar = screen.getByTestId("mobile-timeframe-bar");
      for (const tf of ["5m", "15m", "30m", "1h", "4h", "1d"]) {
        expect(within(bar).getByRole("button", { name: tf })).toBeTruthy();
      }
      fireEvent.click(within(bar).getByRole("button", { name: "4h" }));
      expect(within(bar).getByRole("button", { name: "4h" })).toHaveAttribute("aria-pressed", "true");
      expect(screen.queryAllByRole("switch")).toHaveLength(0);
      fireEvent.click(screen.getByTestId("mobile-layers-toggle"));
      const sheet = screen.getByTestId("aether-modes-popover");
      expect(within(sheet).getAllByRole("switch")).toHaveLength(12);
      const fibo = within(sheet).getByRole("switch", { name: /fibo/i });
      expect(fibo).toHaveAttribute("aria-checked", "false");
      fireEvent.pointerDown(fibo);
      fireEvent.click(fibo);
      expect(within(sheet).getByRole("switch", { name: /fibo/i })).toHaveAttribute("aria-checked", "true");
      fireEvent.keyDown(window, { key: "Escape" });
      expect(screen.queryByTestId("aether-modes-popover")).toBeNull();
      // Timeframes stay reachable in fullscreen too
      fireEvent.click(screen.getByTestId("enter-fullscreen-btn"));
      expect(within(screen.getByTestId("mobile-timeframe-bar")).getByRole("button", { name: "15m" })).toBeTruthy();
      fireEvent.click(screen.getByTestId("exit-fullscreen-btn"));
      expect(screen.queryByTestId("aether-news-sidebar")).toBeNull();
      fireEvent.click(screen.getByTitle("News"));
      expect(screen.getByTestId("aether-news-sidebar")).toBeTruthy();
      fireEvent.keyDown(window, { key: "Escape" });
      expect(screen.queryByTestId("aether-news-sidebar")).toBeNull();
    } finally {
      window.innerWidth = width;
    }
  });

  it("retains the explicit demo flag even with a complete price series", () => {
    const preview = hydrateChartModel("XAUUSD", "1h", null);
    const model = hydrateChartModel("XAUUSD", "1h", { candles: preview.candles, is_live: false } as any);
    expect(model.isLive).toBe(false);
    expect(model.candles).toBe(preview.candles);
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

  it("anchors multi-window descending trend channel to the true dominant macro peak instead of a short 60-bar slice", () => {
    const t0 = Date.UTC(2026, 11, 1, 0, 0, 0);
    const candles: AetherCandle[] = [];
    // Bars 0..49: initial rally into major swing high at bar 50 (~27,700)
    // Bars 50..199: 150-bar descending channel (-8 pts/bar) with real oscillating touches on upper & lower rails
    for (let i = 0; i < 200; i++) {
      let mid: number;
      if (i <= 50) {
        mid = 27000 + (i / 50) * 650;
      } else {
        const dx = i - 50;
        const osc = Math.cos((dx / 45) * Math.PI * 2) * 320;
        mid = 27380 - 8.0 * dx + osc;
      }
      candles.push({
        timestamp: t0 + i * 3600_000,
        open: mid - 12,
        high: mid + 45,
        low: mid - 45,
        close: mid + 10,
        volume: 1200,
      });
    }

    const ch = computeRegressionChannel(candles, 60)!;
    expect(ch).toBeTruthy();
    // Must span the full ~150-bar downtrend from the dominant peak (~bar 50), NOT truncate to last 60 bars!
    expect(ch.startIdx).toBeGreaterThanOrEqual(45);
    expect(ch.startIdx).toBeLessThanOrEqual(62);
    expect(ch.span ?? ch.endIdx - ch.startIdx + 1).toBeGreaterThanOrEqual(135);
    expect(ch.slope).toBeLessThan(-5.0);
    expect(ch.slope).toBeGreaterThan(-11.0);
    expect(ch.r2).toBeGreaterThan(0.65);
    expect((ch.upperTouches?.length ?? 0) + (ch.lowerTouches?.length ?? 0)).toBeGreaterThanOrEqual(4);
  });

  it("solves 360-bar V2 macro channel with telemetry and maintains mathematical consistency under manual horizon lock", () => {
    const t0 = Date.UTC(2026, 11, 1, 0, 0, 0);
    const candles: AetherCandle[] = [];
    for (let i = 0; i < 360; i++) {
      const mid =
        i <= 70
          ? 26400 + (i / 70) * 1400
          : 27480 - 5.5 * (i - 70) + Math.cos(((i - 70) / 55) * Math.PI * 2) * 320;
      candles.push({
        timestamp: t0 + i * 3600_000,
        open: mid - 10,
        high: mid + 42,
        low: mid - 42,
        close: mid + 8,
        volume: 1400,
      });
    }

    const autoCh = computeRegressionChannel(candles, 60)!;
    expect(autoCh).toBeTruthy();
    expect(autoCh.span ?? autoCh.endIdx - autoCh.startIdx + 1).toBeGreaterThanOrEqual(240);
    expect(autoCh.r2).toBeGreaterThanOrEqual(0.7);
    expect(autoCh.positionPct).toBeDefined();
    expect(autoCh.lowerNow!).toBeLessThan(autoCh.midNow!);
    expect(autoCh.midNow!).toBeLessThan(autoCh.upperNow!);

    // Manual horizon lock at 120B and 260B must lock exact startIdx and preserve slope consistency
    const man120 = computeRegressionChannel(candles, { lockedStartIdx: 360 - 120 })!;
    expect(man120.isManual).toBe(true);
    expect(man120.startIdx).toBe(240);
    expect(man120.span).toBe(120);
    expect(man120.slope).toBeLessThan(-3.0);
    expect(man120.slope).toBeGreaterThan(-8.5);

    const man260 = computeRegressionChannel(candles, { lockedStartIdx: 360 - 260 })!;
    expect(man260.isManual).toBe(true);
    expect(man260.startIdx).toBe(100);
    expect(man260.span).toBe(260);
    expect(man260.r2).toBeGreaterThanOrEqual(0.65);
  });

  it("shows inline Trend Channel span & forward ray controls when enabled and resets cleanly to Auto", () => {
    renderStudio();
    expect(screen.queryByTestId("trend-channel-controls")).toBeNull();

    // Turn Trend Channel ON -> inline drawer appears
    fireEvent.click(screen.getByRole("switch", { name: "Trend Channel" }));
    const drawer = screen.getByTestId("trend-channel-controls");
    expect(drawer).toBeTruthy();

    const w = within(drawer);
    const autoBtn = w.getByRole("button", { name: "Auto" });
    expect(autoBtn).toHaveAttribute("aria-pressed", "true");

    // Adjust span slider -> switches from Auto to Manual
    const spanSlider = w.getByRole("slider", { name: "Channel Span" });
    fireEvent.change(spanSlider, { target: { value: "210" } });
    expect(autoBtn).toHaveAttribute("aria-pressed", "false");
    expect(w.getByText("210B")).toBeTruthy();

    // Forward ray +16B toggle
    const ray16 = w.getByRole("button", { name: "+16B" });
    fireEvent.click(ray16);
    expect(ray16).toHaveAttribute("aria-pressed", "true");

    // Click Auto -> resets back to Auto mode
    fireEvent.click(autoBtn);
    expect(autoBtn).toHaveAttribute("aria-pressed", "true");
  });

  it("extracts Historical Macro S/R strictly outside the recent 240B range and supports 1,200B manual channel lock", () => {
    const t0 = Date.UTC(2026, 8, 1, 0, 0, 0);
    const candles: AetherCandle[] = [];
    // 1,200 bars: historical macro peak at bar 180 (~28,400), macro trough at bar 340 (~24,200),
    // and recent 240 bars (960..1199) oscillating strictly inside [25,800 .. 26,800].
    for (let i = 0; i < 1200; i++) {
      let mid = 26300 + Math.sin(i / 28) * 350;
      if (Math.abs(i - 180) <= 15) mid = 27500 - Math.abs(i - 180) * 65;
      else if (Math.abs(i - 340) <= 15) mid = 25100 + Math.abs(i - 340) * 65;
      else if (i >= 960) mid = 26300 + Math.sin((i - 960) / 22) * 320;
      candles.push({
        timestamp: t0 + i * 3600_000,
        open: mid - 12,
        high: mid + 45,
        low: mid - 45,
        close: mid + 10,
        volume: 1200,
      });
    }

    const atr = computeATR(candles.slice(-200), 14);
    const hist = computeHistoricalMacroSr(candles, atr, [], 2, 240);
    expect(hist.length).toBeGreaterThanOrEqual(2);
    const recHi = Math.max(...candles.slice(-240).map((c) => c.high));
    const recLo = Math.min(...candles.slice(-240).map((c) => c.low));
    for (const lv of hist) {
      expect(lv.isHistorical).toBe(true);
      expect(lv.ageBars!).toBeGreaterThanOrEqual(240);
      expect(lv.price > recHi || lv.price < recLo).toBe(true);
    }

    // Auto channel operates on optimal 420B window & maps startIdx cleanly onto global 0..1199 axis
    const autoCh = computeRegressionChannel(candles, 60)!;
    expect(autoCh).toBeTruthy();
    expect(autoCh.startIdx).toBeGreaterThanOrEqual(1200 - 420);
    expect(autoCh.endIdx).toBe(1199);

    // Manual drag back to 900B span locks cleanly onto bar 300
    const man900 = computeRegressionChannel(candles, { lockedStartIdx: 300 })!;
    expect(man900.isManual).toBe(true);
    expect(man900.startIdx).toBe(300);
    expect(man900.span).toBe(900);
  });

  it("uses institutional monthly/weekly VWAP resets, 1d year formatting, and localized fakeout labels", () => {
    // 1) Monthly VWAP reset on 1d prevents multi-year drift across 90 daily bars (3 calendar months)
    const t0 = Date.UTC(2026, 0, 1, 0, 0, 0);
    const daily: AetherCandle[] = [];
    for (let i = 0; i < 90; i++) {
      const p = 100 + i * 2; // strong uptrend: 100 -> 278
      daily.push({
        timestamp: t0 + i * 86_400_000,
        open: p - 0.5,
        high: p + 1,
        low: p - 1,
        close: p,
        volume: 1000,
      });
    }
    const monthlyVwap = computeVWAP(daily, "month");
    const cumVwap = computeVWAP(daily, "none");
    const lastClose = daily[daily.length - 1].close;
    // Monthly reset stays tightly anchored near current month's prices (much closer than cumulative)
    expect(Math.abs(lastClose - monthlyVwap[monthlyVwap.length - 1])).toBeLessThan(
      Math.abs(lastClose - cumVwap[cumVwap.length - 1]) * 0.45
    );

    // 2) formatTimestamp includes YY year on 1d timeframe and HH:mm on intraday timeframes
    expect(formatTimestamp(Date.UTC(2024, 4, 14, 0, 0, 0), "1d")).toBe("14/05/24");
    expect(formatTimestamp(Date.UTC(2024, 4, 14, 15, 30, 0), "1h")).toBe("14/05 15:30");

    // 3) Fakeout probability tag adapts cleanly to EN ("P(fake)") vs TR ("P(sahte)")
    const mockBundle: any = {
      symbol: "NDX.INDX",
      timeframe: "1h",
      candles: daily,
      fakeout: { detector: { call: "BREAKOUT", p_fake: 34 } },
    };
    const modelEn = hydrateChartModel("NDX.INDX", "1h", mockBundle, undefined, { lang: "en" });
    const modelTr = hydrateChartModel("NDX.INDX", "1h", mockBundle, undefined, { lang: "tr" });
    expect(modelEn.fakeoutLabel).toContain("P(fake) 34%");
    expect(modelTr.fakeoutLabel).toContain("P(sahte) 34%");
  });

  it("handles corrupt savedProfiles localStorage safely without crashing", () => {
    localStorage.setItem("forexsai_aether_profiles_v1", '{"corrupt": true}');
    renderStudio();
    expect(screen.getAllByText("NDX").length).toBeGreaterThan(0);
  });

  it("preserves historical pan when toggling Trend Channel +16B/+32B forward rays", () => {
    renderStudio();
    const range = screen.getByRole("slider");
    // Pan all the way back to bar 0 in history
    fireEvent.keyDown(range, { key: "Home" });
    expect(range).toHaveAttribute("aria-valuenow", "0");
    // Turn Trend Channel ON and toggle +16B & +32B forward rays -> MUST stay at bar 0!
    fireEvent.click(screen.getByRole("switch", { name: "Trend Channel" }));
    const drawer = screen.getByTestId("trend-channel-controls");
    fireEvent.click(within(drawer).getByRole("button", { name: "+16B" }));
    expect(range).toHaveAttribute("aria-valuenow", "0");
    fireEvent.click(within(drawer).getByRole("button", { name: "+32B" }));
    expect(range).toHaveAttribute("aria-valuenow", "0");
  });

  it("intercepts Android hardware back event to dismiss mobile bottom sheets and Panorama before navigating away", () => {
    const width = window.innerWidth;
    try {
      window.innerWidth = 390;
      renderStudio();
      // Open News bottom sheet on mobile
      fireEvent.click(screen.getByTitle("News"));
      expect(screen.getByTestId("aether-news-sidebar")).toBeTruthy();

      // Android back event closes News sheet and calls preventDefault()
      const backEv1 = new CustomEvent("forexsai:android-back", { cancelable: true });
      fireEvent(window, backEv1);
      expect(backEv1.defaultPrevented).toBe(true);
      expect(screen.queryByTestId("aether-news-sidebar")).toBeNull();

      // With no overlay open, Android back event is NOT prevented (allows router.back())
      const backEv2 = new CustomEvent("forexsai:android-back", { cancelable: true });
      fireEvent(window, backEv2);
      expect(backEv2.defaultPrevented).toBe(false);
    } finally {
      window.innerWidth = width;
    }
  });

  it("enters and exits immersive Fullscreen mode cleanly via button, Escape, and Android back, with inline quick-layers toggle", () => {
    const { container } = renderStudio();
    const shell = container.firstElementChild as HTMLElement;
    expect(shell).toHaveAttribute("data-fullscreen", "false");
    expect(useMobileStore.getState().chartFullscreen).toBe(false);

    // 1) Enter Fullscreen via dedicated 1-tap Command Bar trigger
    fireEvent.click(screen.getByTestId("enter-fullscreen-btn"));
    expect(shell).toHaveAttribute("data-fullscreen", "true");
    expect(useMobileStore.getState().chartFullscreen).toBe(true);
    expect(document.body.style.overflow).toBe("hidden");
    expect(screen.getByTestId("aether-fullscreen-hud")).toBeTruthy();
    // Layer ribbon is hidden by default in Fullscreen for maximum chart area
    expect(screen.queryAllByRole("switch")).toHaveLength(0);

    // 2) Toggle Quick Layers right inside Fullscreen
    fireEvent.click(screen.getByTestId("fs-layers-toggle"));
    expect(screen.getAllByRole("switch")).toHaveLength(12);
    fireEvent.click(screen.getByTestId("fs-layers-toggle"));
    expect(screen.queryAllByRole("switch")).toHaveLength(0);

    // 3) Exit Fullscreen via Exit button
    fireEvent.click(screen.getByTestId("exit-fullscreen-btn"));
    expect(shell).toHaveAttribute("data-fullscreen", "false");
    expect(useMobileStore.getState().chartFullscreen).toBe(false);
    expect(document.body.style.overflow).toBe("");
    expect(screen.getAllByRole("switch")).toHaveLength(12);

    // 4) Enter again and verify Escape exits cleanly
    fireEvent.click(screen.getByTestId("enter-fullscreen-btn"));
    expect(shell).toHaveAttribute("data-fullscreen", "true");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(shell).toHaveAttribute("data-fullscreen", "false");
    expect(useMobileStore.getState().chartFullscreen).toBe(false);

    // 5) Enter again and verify Android hardware back exits Fullscreen first
    fireEvent.click(screen.getByTestId("enter-fullscreen-btn"));
    const backEv = new CustomEvent("forexsai:android-back", { cancelable: true });
    fireEvent(window, backEv);
    expect(backEv.defaultPrevented).toBe(true);
    expect(shell).toHaveAttribute("data-fullscreen", "false");
    expect(useMobileStore.getState().chartFullscreen).toBe(false);

    // 6) On iPhone/iOS userAgent, entering Fullscreen MUST NEVER invoke DOM requestFullscreen
    // (prevents Apple's portrait-frozen WKFullScreenWindowController landscape bug) and lets users switch symbols inside Fullscreen
    const origUa = navigator.userAgent;
    Object.defineProperty(navigator, "userAgent", {
      value: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15",
      configurable: true,
    });
    const reqFsMock = vi.fn().mockResolvedValue(undefined);
    (shell as HTMLElement & { requestFullscreen?: typeof reqFsMock }).requestFullscreen = reqFsMock;
    try {
      fireEvent.click(screen.getByTestId("enter-fullscreen-btn"));
      expect(shell).toHaveAttribute("data-fullscreen", "true");
      expect(reqFsMock).not.toHaveBeenCalled();

      // Switch symbol directly inside Fullscreen HUD without exiting Fullscreen
      const fsHud = screen.getByTestId("aether-fullscreen-hud");
      fireEvent.click(within(fsHud).getByRole("button", { name: /NDX · Markets/i }));
      fireEvent.click(screen.getByRole("button", { name: /DAX/i }));
      expect(within(fsHud).getByText("DAX")).toBeTruthy();
      expect(shell).toHaveAttribute("data-fullscreen", "true");

      fireEvent.click(screen.getByTestId("exit-fullscreen-btn"));
      expect(shell).toHaveAttribute("data-fullscreen", "false");
    } finally {
      Object.defineProperty(navigator, "userAgent", { value: origUa, configurable: true });
    }
  });
});
