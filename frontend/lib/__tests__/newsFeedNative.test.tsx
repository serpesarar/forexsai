import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/mobile/nativeBridge", () => ({ isNativePlatform: () => true }));
import { useNewsStream } from "@/lib/api/newsFeed";

const story = (id: string) => ({ id, headline: id, relevance: 90, importance: "high", symbols: [], display_at: "2026-12-30T00:00:00Z" });
const reply = (ids: string[]) => ({ ok: true, json: async () => ({ items: ids.map(story) }) });

describe("useNewsStream telefon uygulamasında", () => {
  const eventSource = vi.fn();
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.stubGlobal("EventSource", eventSource);
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("SSE açmaz, listeyi düzenli yeniler ve canlı görünür", async () => {
    const fetchMock = vi.fn().mockResolvedValue(reply(["a"]));
    vi.stubGlobal("fetch", fetchMock);
    const { result, unmount } = renderHook(() => useNewsStream(null, "medium"));
    await waitFor(() => expect(result.current.live).toBe(true));
    expect(eventSource).not.toHaveBeenCalled();

    fetchMock.mockResolvedValue(reply(["b", "a"]));
    await act(async () => { await vi.advanceTimersByTimeAsync(15_100); });
    expect(result.current.items.map((s) => s.id)).toEqual(["b", "a"]);

    fetchMock.mockRejectedValue(new Error("ağ yok"));
    await act(async () => { await vi.advanceTimersByTimeAsync(15_100); });
    expect(result.current.live).toBe(false);
    expect(result.current.items).toHaveLength(2);

    unmount();
    const calls = fetchMock.mock.calls.length;
    await vi.advanceTimersByTimeAsync(40_000);
    expect(fetchMock).toHaveBeenCalledTimes(calls);
  });
});
