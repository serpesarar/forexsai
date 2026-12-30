import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, within, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fetcher } from "@/lib/api";
import { useI18nStore } from "@/lib/i18n/store";
import { AetherChartStudio } from "../AetherChartStudio";
import { CHART_TYPES } from "../StudioControls";
import { AETHER_I18N } from "../i18n";
import { generatePreviewCandles, formatTimestamp, TF_MINUTES } from "../chartMath";
import { TIMEFRAMES } from "../useAetherBundle";
import type { AetherTimeframe } from "../types";

vi.mock("@/lib/api", () => ({ fetcher: vi.fn() }));
const symbol = "NDX.INDX";
function bundle(timeframe: AetherTimeframe, live = false) {
  return {
    symbol,
    timeframe,
    is_live: live,
    candles: generatePreviewCandles(symbol, timeframe),
    time_machine: { band: { p5: 26700, p50: 27000, p95: 27500 } },
  };
}
function mount(live = false) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  for (const tf of TIMEFRAMES) {
    if (!live || tf === "1h") qc.setQueryData(["aether-bundle", symbol, tf], bundle(tf, live));
  }
  render(
    <QueryClientProvider client={qc}>
      <AetherChartStudio />
    </QueryClientProvider>,
  );
}
function open() {
  if (!screen.queryByRole("button", { name: "Panorama" })) fireEvent.click(screen.getByRole("button", { name: "More tools" }));
  fireEvent.click(screen.getByRole("button", { name: "Panorama" }));
  return within(screen.getByRole("dialog", { name: "Panorama" }));
}

describe("Panorama", () => {
  beforeEach(() => {
    vi.mocked(fetcher).mockReset().mockResolvedValue(null);
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        disconnect() {}
      },
    );
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    localStorage.clear();
    useI18nStore.setState({ locale: "en" });
  });
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it.each(TIMEFRAMES)(
    "switches to %s, fits all bars and keeps the selected interval across all seven styles",
    (tf) => {
      mount();
      const wide = open();
      fireEvent.click(wide.getByRole("button", { name: tf }));
      const bars = bundle(tf).candles;
      expect(bars[1].timestamp - bars[0].timestamp).toBe(TF_MINUTES[tf] * 60000);
      const range =
        formatTimestamp(bars[0].timestamp, tf) + " – " + formatTimestamp(bars[bars.length - 1].timestamp, tf);
      expect(CHART_TYPES).toHaveLength(7);
      for (const style of CHART_TYPES) {
        fireEvent.click(wide.getByRole("button", { name: "Chart type" }));
        const name = AETHER_I18N.en.chartTypes[style].short;
        fireEvent.click(wide.getByRole("button", { name }));
        expect(wide.getByLabelText("NDX · " + tf + " · " + name)).toBeInTheDocument();
        expect(wide.getByRole("slider")).toHaveAttribute("aria-valuetext", range);
        expect(wide.getByRole("button", { name: tf })).toHaveAttribute("aria-pressed", "true");
      }
      fireEvent.click(wide.getByRole("button", { name: "Exit panorama" }));
      expect(screen.getByLabelText("NDX · 1h · Candles")).toBeTruthy();
    },
  );
  it("retains the zoom when toggling projections, and remembers the aspect ratio", () => {
    mount();
    const wide = open();
    const dialog = screen.getByRole("dialog");
    fireEvent.keyDown(dialog, { key: "+" });
    const range = wide.getByRole("slider").getAttribute("aria-valuetext");
    expect(wide.getByRole("slider")).not.toHaveAttribute("aria-valuenow", "0");
    fireEvent.click(wide.getByRole("button", { name: "Selected layers" }));
    expect(wide.getByRole("slider")).toHaveAttribute("aria-valuetext", range);
    fireEvent.keyDown(dialog, { key: "0" });
    expect(wide.getByRole("slider")).toHaveAttribute("aria-valuenow", "0");
    fireEvent.click(wide.getByRole("button", { name: "21:9" }));
    fireEvent.keyDown(dialog, { key: "p" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(open().getByRole("button", { name: "21:9" })).toHaveAttribute("aria-pressed", "true");
  });
  it("can open both MTF and cross-symbol panes without changing the paired charts", () => {
    mount();
    fireEvent.click(screen.getByRole("button", { name: "More tools" }));
    fireEvent.click(screen.getByRole("button", { name: "Single chart" }));
    const wide = open();
    fireEvent.click(wide.getByRole("button", { name: "Switch chart" }));
    expect(wide.getByLabelText("NDX · 5m · Candles")).toBeTruthy();
    fireEvent.click(wide.getByRole("button", { name: "Exit panorama" }));
    if (!screen.queryByRole("button", { name: /^Two timeframes/ })) fireEvent.click(screen.getByRole("button", { name: "More tools" }));
    fireEvent.click(screen.getByRole("button", { name: /^Two timeframes/ }));
    const cross = open();
    fireEvent.click(cross.getByRole("button", { name: "Switch chart" }));
    expect(cross.getByLabelText("XAUUSD · 1h · Candles")).toBeTruthy();
    fireEvent.click(cross.getByRole("button", { name: "Exit panorama" }));
    expect(screen.getAllByRole("slider")).toHaveLength(2);
  });
  it("rejects an incorrect timeframe in a live view, retries and never substitutes demo prices", async () => {
    vi.mocked(fetcher).mockImplementation(async (path) =>
      String(path).includes("timeframe=4h") ? bundle("5m", true) : null,
    );
    mount(true);
    const wide = open();
    fireEvent.click(wide.getByRole("button", { name: "4h" }));
    const retry = await wide.findByRole("button", { name: "Retry" });
    expect(wide.queryByRole("slider")).toBeNull();
    vi.mocked(fetcher).mockResolvedValue(bundle("4h", true));
    fireEvent.click(retry);
    await waitFor(() => expect(wide.getByLabelText("NDX · 4h · Candles")).toBeTruthy());
    expect(wide.queryByText("Sample data")).toBeNull();
  });

  it("keeps the active timeframe when an earlier request completes late", async () => {
    let resolveSlow: (v: ReturnType<typeof bundle>) => void;
    const slow = new Promise<ReturnType<typeof bundle>>((resolve) => {
      resolveSlow = resolve;
    });
    vi.mocked(fetcher).mockImplementation(async (url) => {
      const path = String(url);
      if (path.includes("timeframe=15m")) return slow;
      if (path.includes("timeframe=30m")) return bundle("30m", true);
      return null;
    });
    mount(true);
    const wide = open();
    fireEvent.click(wide.getByRole("button", { name: "15m" }));
    expect(wide.getByRole("status")).toHaveTextContent("Loading bars");
    fireEvent.click(wide.getByRole("button", { name: "30m" }));
    expect(await wide.findByLabelText("NDX · 30m · Candles")).toBeInTheDocument();
    resolveSlow!(bundle("15m", true));
    await slow;
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(wide.getByLabelText("NDX · 30m · Candles")).toBeInTheDocument();
  });

  it("handles pinch, drag, fit, navigator keys and Escape inside the style picker", () => {
    mount();
    const wide = open();
    const canvas = wide.getByLabelText("NDX · 1h · Candles");
    const wrap = canvas.parentElement!;
    vi.spyOn(wrap, "getBoundingClientRect").mockReturnValue({
      width: 844,
      height: 240,
      left: 0,
      top: 0,
    } as DOMRect);
    const slider = wide.getByRole("slider");
    const touch = (clientX: number) => ({ clientX, clientY: 90 });
    fireEvent.touchStart(wrap, { touches: [touch(200), touch(400)] });
    fireEvent.touchMove(wrap, { touches: [touch(100), touch(500)] });
    fireEvent.touchEnd(wrap, { touches: [] });
    const zoom = Number(slider.getAttribute("aria-valuenow"));
    expect(zoom).toBeGreaterThan(0);
    fireEvent.mouseDown(wrap, { clientX: 500, clientY: 90 });
    fireEvent.mouseMove(wrap, { clientX: 410, clientY: 90 });
    fireEvent.mouseUp(wrap);
    expect(Number(slider.getAttribute("aria-valuenow"))).toBeGreaterThan(zoom);
    fireEvent.keyDown(slider, { key: "Home" });
    expect(slider).toHaveAttribute("aria-valuenow", "0");
    fireEvent.keyDown(slider, { key: "End" });
    expect(Number(slider.getAttribute("aria-valuenow"))).toBeGreaterThan(zoom);
    fireEvent.doubleClick(wrap);
    expect(slider.querySelector("div")).toHaveStyle({ width: "100%" });
    const menu = wide.getByRole("button", { name: "Chart type" });
    fireEvent.click(menu);
    fireEvent.keyDown(menu, { key: "Escape" });
    expect(menu).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("dialog")).toBeTruthy();
    fireEvent.keyDown(menu, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
