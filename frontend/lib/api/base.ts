const FALLBACK_API_BASE = "https://upbeat-flow-production.up.railway.app";
const DEVELOPMENT_API_BASE = "http://localhost:8000";

const LOCAL_HOST_PATTERN = /^(localhost|127(?:\.[0-9]+){3}|0\.0\.0\.0)(:\d+)?(\/.*)?$/i;

function trimTrailingSlash(value: string): string {
  return value.replace(/\/+$/, "");
}

export function normalizeApiBase(rawValue?: string | null): string {
  const candidate = (rawValue ?? "").trim();

  if (!candidate) {
    return FALLBACK_API_BASE;
  }

  if (/^https?:\/\//i.test(candidate)) {
    return trimTrailingSlash(candidate);
  }

  if (candidate.startsWith("//")) {
    return trimTrailingSlash(`https:${candidate}`);
  }

  if (candidate.startsWith("/")) {
    return trimTrailingSlash(candidate);
  }

  const sanitized = candidate.replace(/^\/+/, "");
  const protocol = LOCAL_HOST_PATTERN.test(sanitized) ? "http" : "https";
  return trimTrailingSlash(`${protocol}://${sanitized}`);
}

function isCapacitorNativeRuntime(): boolean {
  if (typeof window === "undefined") return false;
  try {
    const cap = (window as unknown as { Capacitor?: { isNativePlatform?: () => boolean } }).Capacitor;
    if (cap?.isNativePlatform?.()) return true;
    const proto = window.location?.protocol || "";
    if (proto === "capacitor:" || proto === "ionic:") return true;
  } catch {
    // ignore
  }
  return false;
}

export function getApiBase(): string {
  const rawEnv = (process.env.NEXT_PUBLIC_API_URL ?? "").trim();

  // In native iOS/Android builds, never fall back to unreachable device-local localhost:8000
  if (isCapacitorNativeRuntime()) {
    if (rawEnv && !LOCAL_HOST_PATTERN.test(rawEnv.replace(/^https?:\/\//i, ""))) {
      return normalizeApiBase(rawEnv);
    }
    return FALLBACK_API_BASE;
  }

  if (rawEnv) {
    return normalizeApiBase(rawEnv);
  }

  if (process.env.NODE_ENV === "development") {
    return DEVELOPMENT_API_BASE;
  }

  return FALLBACK_API_BASE;
}

export function buildApiUrl(endpoint: string): string {
  const normalizedEndpoint = endpoint.startsWith("/") ? endpoint : `/${endpoint}`;
  return `${getApiBase()}${normalizedEndpoint}`;
}

export function buildWebSocketUrl(endpoint: string): string {
  const normalizedEndpoint = endpoint.startsWith("/") ? endpoint : `/${endpoint}`;
  const apiBase = getApiBase();

  const absoluteBase = /^https?:\/\//i.test(apiBase)
    ? apiBase
    : typeof window !== "undefined"
      ? new URL(apiBase || "/", window.location.origin).toString().replace(/\/+$/, "")
      : "http://localhost:8000";

  const websocketBase = absoluteBase.replace(/\/api\/?$/, "").replace(/^http/i, "ws");
  return `${websocketBase}${normalizedEndpoint}`;
}