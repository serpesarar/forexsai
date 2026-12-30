import { useNeuralLocale } from "@/components/neural/i18n";
import { authenticatedFetch } from "@/lib/api/authenticatedFetch";
import { buildApiUrl } from "@/lib/api/base";

export const SUPPORT_EMAIL = "support@forexsai.com";

export class AccountError extends Error {
  constructor(readonly status: number, readonly detail?: string, readonly code?: string) {
    super(detail ?? `HTTP ${status}`);
  }
}

export async function accountRequest(path: string, method: "PUT" | "POST" | "DELETE", body: unknown): Promise<void> {
  const res = await authenticatedFetch(buildApiUrl(path), { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (res.ok) return;
  const data = await res.json().catch(() => null);
  throw new AccountError(res.status, typeof data?.detail === "string" ? data.detail : undefined, data?.error_code);
}

/** Sunucu sürümünde uç nokta yoksa (404/405) kullanıcıyı çıkmazda bırakmaz, destek adresini söyler. */
export function useAccountError() {
  const { L } = useNeuralLocale();
  return (err: unknown): string => {
    if (!(err instanceof AccountError)) return L("Bağlantı kurulamadı. Tekrar dener misin?", "We couldn't connect. Could you try again?");
    if (err.status === 404 || err.status === 405) return L(`Bunu şu an buradan yapamıyoruz. ${SUPPORT_EMAIL} adresine yaz, biz halledelim.`, `We can't do this here right now. Write to ${SUPPORT_EMAIL} and we'll take care of it.`);
    if (err.code === "INVALID_CREDENTIALS") return L("Şifren doğru değil. Tekrar dener misin?", "That's not your current password. Could you try again?");
    if (err.code === "WEAK_PASSWORD") return L("Yeni şifre çok kısa.", "The new password is too short.");
    return (L("tr", "en") === "tr" ? err.detail : undefined) ?? L("Olmadı. Tekrar dener misin?", "That didn't work. Could you try again?");
  };
}
