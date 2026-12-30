// @ts-nocheck
/** Alarm sayfası: dolu liste, hata ve kurma akışı. fetch sahte; ağ yok. */
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

const send = vi.fn();
vi.mock("@/lib/api/authenticatedFetch", () => ({ authenticatedFetch: (...a: any[]) => send(...a) }));

import { I18nProvider } from "@/lib/i18n";
import { useI18nStore } from "@/lib/i18n/store";
import AlertsPage from "../app/alerts/page";

const base = { ref_price: null, at_utc: null, pct: null, label: null, source: "manual", one_shot: true, notify_telegram: true, created_at: "2026-12-01T10:00:00Z", triggered_at: null, triggered_price: null };
const list = {
  alerts: [
    { ...base, id: 1, symbol: "XAUUSD", kind: "above", price: 3600, status: "active", label: "haber öncesi" },
    { ...base, id: 2, symbol: "NDX", kind: "pct_move", price: null, pct: 1.5, status: "disabled" },
    { ...base, id: 3, symbol: "USOIL", kind: "below", price: 75, status: "triggered", triggered_at: "2026-12-20T10:00:00Z", triggered_price: 74.9 },
  ],
  service: { enabled: true, interval_s: 60, last_run: { at: "2026-12-29T10:00:00Z", checked: 1, triggered: 0, error: null } },
};
const reply = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });
const show = () => render(<QueryClientProvider client={new QueryClient()}><I18nProvider><AlertsPage /></I18nProvider></QueryClientProvider>);

beforeEach(() => {
  localStorage.setItem("locale", "tr");
  useI18nStore.setState({ locale: "tr" });
  send.mockReset();
  send.mockImplementation(async () => reply(200, list));
});

describe("AlertsPage", () => {
  it("tells each alert as a sentence and filters by state", async () => {
    show();
    expect(await screen.findByText(/^Altın 3\.600.* üstüne çıkınca$/)).toBeTruthy();
    expect(screen.getByText(/^Nasdaq 100 %1,50? oynayınca$/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Gerçekleşen 1" }));
    expect(screen.queryByText(/^Altın/)).toBeNull();
    expect(screen.getByText(/^Petrol.*altına inince$/)).toBeTruthy();
  });
  it("pauses an alert with the right request", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: /^Durdur: Altın/ }));
    await waitFor(() => expect(send.mock.calls.some(([url, o]) => url.endsWith("/api/alerts/1") && o.method === "PATCH" && JSON.parse(o.body).status === "disabled")).toBe(true));
  });
  it("says so when deleting fails", async () => {
    send.mockImplementation(async (_u, o) => o?.method === "DELETE" ? reply(500, {}) : reply(200, list));
    show();
    fireEvent.click(await screen.findByRole("button", { name: /^Sil: Altın/ }));
    expect((await screen.findByRole("alert")).textContent).toContain("Bu olmadı");
  });
  it("creates an alert from the form", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Alarm kur" }));
    fireEvent.change(screen.getByLabelText("Fiyat"), { target: { value: "28000" } });
    fireEvent.click(screen.getByRole("button", { name: "Alarmı kur" }));
    await waitFor(() => {
      const post = send.mock.calls.find(([, o]) => o?.method === "POST");
      expect(JSON.parse(post[1].body)).toEqual({ symbol: "NDX", kind: "above", one_shot: true, price: 28000 });
    });
  });
  it("asks for sign-in only when access is refused", async () => {
    send.mockImplementation(async () => reply(500, {}));
    const { unmount } = show();
    expect(await screen.findByRole("button", { name: "Yeniden dene" })).toBeTruthy();
    unmount();
    send.mockImplementation(async () => reply(403, {}));
    show();
    expect(await screen.findByRole("link", { name: "Giriş yap" })).toBeTruthy();
  });
});
