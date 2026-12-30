// @ts-nocheck
/** Güvenlik sayfası: şifre değiştirme ve hesap silme. fetch sahte; gerçek hesap kullanılmaz. */
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

const send = vi.fn();
const push = vi.fn();
const logout = vi.fn(async () => {});
vi.mock("@/lib/api/authenticatedFetch", () => ({ authenticatedFetch: (...a: any[]) => send(...a) }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, replace: vi.fn() }), usePathname: () => "/account/settings" }));
vi.mock("@/components/AuthGuard", () => ({ default: ({ children }) => children }));

import { I18nProvider } from "@/lib/i18n";
import { useI18nStore } from "@/lib/i18n/store";
import { useAuthStore } from "@/lib/auth/store";
import SettingsPage from "../app/account/settings/page";

const reply = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status });
const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const changePassword = () => {
  type("Şimdiki şifren", "eski-deneme-1");
  type("Yeni şifren", "yeni-deneme-1");
  fireEvent.click(screen.getByRole("button", { name: "Şifreyi değiştir" }));
};

beforeEach(() => {
  localStorage.setItem("locale", "tr");
  useI18nStore.setState({ locale: "tr" });
  useAuthStore.setState({ logout });
  [send, push, logout].forEach((f) => f.mockClear());
  send.mockImplementation(async () => reply(200));
  render(<I18nProvider><SettingsPage /></I18nProvider>);
});

describe("SettingsPage", () => {
  it("changes the password and confirms it", async () => {
    changePassword();
    expect(await screen.findByText("Şifren değişti.")).toBeTruthy();
    const [url, o] = send.mock.calls[0];
    expect(url).toContain("/api/auth/change-password");
    expect(JSON.parse(o.body)).toEqual({ current_password: "eski-deneme-1", new_password: "yeni-deneme-1" });
  });
  it("shows the server's reason for a wrong password", async () => {
    send.mockImplementation(async () => reply(403, { detail: "Mevcut şifre hatalı.", error_code: "INVALID_CREDENTIALS" }));
    changePassword();
    expect((await screen.findByRole("alert")).textContent).toContain("Şifren doğru değil");
  });
  it("refuses a password the server would find too short", async () => {
    type("Şimdiki şifren", "eski-deneme-1");
    type("Yeni şifren", "yedikar");
    fireEvent.click(screen.getByRole("button", { name: "Şifreyi değiştir" }));
    expect((await screen.findByRole("alert")).textContent).toContain("en az 8");
    expect(send).not.toHaveBeenCalled();
  });
  it("points to support while the server lacks the feature", async () => {
    send.mockImplementation(async () => reply(404));
    changePassword();
    expect((await screen.findByRole("alert")).textContent).toContain("support@forexsai.com");
  });
  it("deletes only after the word and the password are given", async () => {
    fireEvent.click(screen.getByRole("button", { name: "Hesabımı silmek istiyorum" }));
    const button = screen.getByRole("button", { name: "Kalıcı olarak sil" });
    type("Şifren", "eski-deneme-1");
    expect(button.disabled).toBe(true);
    type("Emin olmak için SİL yaz", "sil");
    expect(button.disabled).toBe(false);
    fireEvent.click(button);
    await waitFor(() => expect(push).toHaveBeenCalledWith("/"));
    expect(send.mock.calls[0][1].method).toBe("DELETE");
    expect(logout).toHaveBeenCalledOnce();
  });
  it("keeps the session when deletion fails", async () => {
    send.mockImplementation(async () => reply(503));
    fireEvent.click(screen.getByRole("button", { name: "Hesabımı silmek istiyorum" }));
    type("Şifren", "eski-deneme-1");
    type("Emin olmak için SİL yaz", "SİL");
    fireEvent.click(screen.getByRole("button", { name: "Kalıcı olarak sil" }));
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(logout).not.toHaveBeenCalled();
  });
});
