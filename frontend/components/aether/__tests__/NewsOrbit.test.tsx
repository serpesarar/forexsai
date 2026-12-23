import React from "react";
import { describe, it, expect, beforeEach, vi } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useI18nStore } from "@/lib/i18n/store";
import { AetherChartStudio } from "../AetherChartStudio";
import { generatePreviewCandles } from "../chartMath";
import { newsWindow } from "../orbit";
import type { NewsMarkerItem } from "../types";

vi.mock("@/lib/api", () => ({ fetcher: vi.fn().mockResolvedValue(null) }));
const candles = generatePreviewCandles("NDX.INDX", "1h");
const stories: NewsMarkerItem[] = Array.from({ length: 10 }, (_, i) => ({
  id: "story" + i,
  headline_en: "Market event " + i,
  headline_tr: "Piyasa " + i,
  source: "Wire" + i,
  timestamp_ms: candles[99 - i * 6].timestamp,
  symbols: ["NDX.INDX"],
  affects_current: true,
  candle_index: 99 - i * 6,
  status: i === 2 ? "permanent" : "info",
  direction: "up",
  news_tone: i === 2 ? "negative" : i < 2 ? "positive" : undefined,
  move_pct: 0.21,
  threshold_pct: 0.25,
  score: 70 + i,
  reasoning_tr: "",
  reasoning_en: "Report " + i,
}));
function mount() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  qc.setQueryData(["aether-bundle", "NDX.INDX", "1h"], {
    symbol: "NDX.INDX",
    timeframe: "1h",
    is_live: false,
    candles,
    news: { matched_markers: stories, all_items: stories },
  });
  render(
    <QueryClientProvider client={qc}>
      <AetherChartStudio />
    </QueryClientProvider>,
  );
  fireEvent.click(screen.getByTitle("News"));
  return within(screen.getByTestId("aether-news-sidebar"));
}
describe("News Orbit", () => {
  beforeEach(() => {
    localStorage.clear();
    useI18nStore.setState({ locale: "en" });
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        disconnect() {}
      },
    );
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  });
  it("shows at most eight orbital targets without removing timeline entries and focuses the linked candle", () => {
    const panel = mount();
    const ring = within(panel.getByRole("group", { name: "Latest eight stories" }));
    expect(ring.getAllByRole("button")).toHaveLength(8);
    expect(panel.getAllByRole("article")).toHaveLength(10);
    const previous = screen.getByRole("slider").getAttribute("aria-valuenow");
    const node = ring.getByRole("button", { name: "Market event 7" });
    fireEvent.mouseEnter(node);
    expect(panel.getAllByText("Market event 7")).toHaveLength(2);
    expect(screen.getByRole("slider").getAttribute("aria-valuenow")).toBe(previous);
    fireEvent.click(node);
    expect(panel.getAllByText("Market event 7")).toHaveLength(1);
    expect(screen.getByRole("slider").getAttribute("aria-valuenow")).not.toBe(previous);
    expect(panel.getByText("Report 7")).toBeTruthy();
    expect(panel.getByRole("img", { name: /Linked candle/ })).toBeTruthy();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(panel.queryByText("Report 7")).toBeNull();
  });
  it("combines full text search, bookmarks, score ranking and macro filters", () => {
    const panel = mount();
    fireEvent.click(panel.getByTitle("Sort by impact score"));
    expect(panel.getAllByRole("article")[0]).toHaveTextContent("Market event 9");
    fireEvent.click(panel.getByTitle("Search headlines, sources or symbols"));
    fireEvent.change(panel.getByRole("textbox"), { target: { value: "WIRE2" } });
    expect(panel.getAllByRole("article")).toHaveLength(1);
    fireEvent.click(panel.getByTitle("Save"));
    expect(JSON.parse(localStorage.getItem("forexsai_orbit_saved_v1")!)).toEqual(["story2"]);
    fireEvent.click(panel.getByTitle("Search headlines, sources or symbols"));
    fireEvent.click(panel.getByTitle("Starred news"));
    fireEvent.click(panel.getByRole("button", { name: "Macro" }));
    expect(panel.getAllByRole("article")).toHaveLength(1);
    expect(panel.getByText("Market event 2")).toBeTruthy();
  });
  it("uses the news tone independently of movement, follows filters and remembers the option", () => {
    const panel = mount();
    const toggle = panel.getByRole("switch", { name: "Color by news tone" });
    expect(toggle).toHaveAttribute("aria-checked", "false");
    fireEvent.click(toggle);
    const aside = screen.getByTestId("aether-news-sidebar");
    expect(aside).toHaveAttribute("data-balance", "positive");
    expect(
      panel
        .getAllByRole("article")
        .slice(0, 4)
        .map((el) => el.dataset.tone),
    ).toEqual(["positive", "positive", "negative", "neutral"]);
    expect(panel.getByRole("group").querySelectorAll("button")[2]).toHaveAttribute("data-tone", "negative");
    fireEvent.click(panel.getByRole("button", { name: "Macro" }));
    expect(aside).toHaveAttribute("data-balance", "negative");
    expect(panel.getByRole("article")).toHaveTextContent("Negative");
    expect(panel.getByRole("article")).toHaveTextContent("+0.21%");
    fireEvent.keyDown(window, { key: "f" });
    fireEvent.keyDown(window, { key: "f" });
    expect(screen.getByRole("switch", { name: "Color by news tone" })).toHaveAttribute("aria-checked", "true");
    expect(JSON.parse(localStorage.getItem("forexsai_aether_prefs_v1")!).newsColors).toBe(true);
    fireEvent.click(screen.getByRole("switch", { name: "Color by news tone" }));
    expect(screen.getByTestId("aether-news-sidebar")).not.toHaveAttribute("data-balance");
  });
  it("never fills missing future bars, other instruments or invalid candle indices", () => {
    const latest = { ...stories[0], candle_index: candles.length - 1 };
    expect(newsWindow(latest, candles)).toEqual({ bars: candles.slice(-7), focus: 6 });
    expect(newsWindow({ ...latest, affects_current: false }, candles)).toBeNull();
    expect(newsWindow({ ...latest, candle_index: candles.length }, candles)).toBeNull();
    expect(newsWindow({ ...latest, candle_index: null }, candles)).toBeNull();
    expect(newsWindow({ ...latest, candle_index: 0 }, candles)).toEqual({
      bars: candles.slice(0, 7),
      focus: 0,
    });
  });
});
