import { buildApiUrl } from "@/lib/api/base";
import { replyCode } from "@/lib/auth/replyCode";

const TIMEOUT_MS = 20_000;

export interface AuthReply<T = Record<string, unknown>> {
  ok: boolean;
  code: string | null;
  data: T | null;
}

export async function postAuth<T = Record<string, unknown>>(path: string, body: unknown): Promise<AuthReply<T>> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  try {
    const res = await fetch(buildApiUrl(`/api/auth/${path}`), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    const data = await res.json().catch(() => null);
    if (res.ok && data?.success !== false) return { ok: true, code: null, data };
    return { ok: false, code: replyCode(res.status, data), data: null };
  } catch {
    return { ok: false, code: "NETWORK", data: null };
  } finally {
    clearTimeout(timer);
  }
}
