"use client";

import { Capacitor } from "@capacitor/core";
import { App } from "@capacitor/app";
import { Device } from "@capacitor/device";
import { Directory, Filesystem } from "@capacitor/filesystem";
import { Haptics, ImpactStyle, NotificationType } from "@capacitor/haptics";
import { Network, type ConnectionStatus } from "@capacitor/network";
import {
  PushNotifications,
  type ActionPerformed,
  type PushNotificationSchema,
  type Token,
} from "@capacitor/push-notifications";
import { ScreenOrientation } from "@capacitor/screen-orientation";
import { Share } from "@capacitor/share";
import { SplashScreen } from "@capacitor/splash-screen";
import { StatusBar, Style } from "@capacitor/status-bar";
import { KeepAwake } from "@capacitor-community/keep-awake";
import { BiometryType, NativeBiometric } from "@capgo/capacitor-native-biometric";
import { WEB_VIBRATION, type HapticName } from "@/lib/feedback/tokens";

export type MobilePlatform = "ios" | "android" | "web";

export interface BiometricCapability {
  available: boolean;
  label: "Face ID" | "Touch ID" | "Fingerprint" | "Biometrics" | "None";
  biometryType: BiometryType;
}

export interface ParsedDeepLink {
  path: string;
  symbol?: string;
  timeframe?: string;
}

const SECURE_KEY_PREFIX = "com.forexsai.app.secure.";
let webWakeLockSentinel: WakeLockSentinel | null = null;
let hapticsAllowed = true;
let lastHapticAt = -Infinity;

/** Son titreşimden bu yana geçen süre (ms); geri bildirim motoru çift titreşimi bununla önler. */
export function sinceLastHaptic(): number {
  return performance.now() - lastHapticAt;
}

function vibrateWeb(cue: HapticName): void {
  // Tarayıcı, sayfaya hiç dokunulmadan titreşime izin vermez ve konsola uyarı yazar
  if (typeof navigator === "undefined" || !("vibrate" in navigator) || navigator.userActivation?.hasBeenActive === false) return;
  navigator.vibrate(WEB_VIBRATION[cue]);
}

export function setHapticsAllowed(enabled: boolean): void {
  hapticsAllowed = enabled;
}

export function isNativePlatform(): boolean {
  try {
    return Capacitor.isNativePlatform();
  } catch {
    return false;
  }
}

export function getMobilePlatform(): MobilePlatform {
  try {
    const p = Capacitor.getPlatform();
    if (p === "ios" || p === "android") return p;
    return "web";
  } catch {
    return "web";
  }
}

/* =========================================================================
 * HAPTICS (Tactile feedback with safe web vibration fallback)
 * ========================================================================= */
export async function hapticImpact(style: "light" | "medium" | "heavy" = "light"): Promise<void> {
  if (!hapticsAllowed) return;
  lastHapticAt = performance.now();
  try {
    if (isNativePlatform()) {
      const map = {
        light: ImpactStyle.Light,
        medium: ImpactStyle.Medium,
        heavy: ImpactStyle.Heavy,
      };
      await Haptics.impact({ style: map[style] });
      return;
    }
    vibrateWeb(style === "light" ? "press" : "firm");
  } catch {
    // Ignore on unsupported devices
  }
}

export async function hapticSelection(): Promise<void> {
  if (!hapticsAllowed) return;
  lastHapticAt = performance.now();
  try {
    if (isNativePlatform()) {
      await Haptics.selectionChanged();
      return;
    }
    vibrateWeb("selection");
  } catch {
    // Ignore
  }
}

export async function hapticNotification(type: "success" | "warning" | "error"): Promise<void> {
  if (!hapticsAllowed) return;
  lastHapticAt = performance.now();
  try {
    if (isNativePlatform()) {
      const map = {
        success: NotificationType.Success,
        warning: NotificationType.Warning,
        error: NotificationType.Error,
      };
      await Haptics.notification({ type: map[type] });
      return;
    }
    vibrateWeb(type);
  } catch {
    // Ignore
  }
}

/* =========================================================================
 * BIOMETRIC AUTHENTICATION & SECURE KEYCHAIN / KEYSTORE
 * ========================================================================= */
export async function checkBiometricCapability(): Promise<BiometricCapability> {
  if (!isNativePlatform()) {
    return { available: false, label: "None", biometryType: BiometryType.NONE };
  }
  try {
    const res = await NativeBiometric.isAvailable({ useFallback: true });
    let label: BiometricCapability["label"] = "Biometrics";
    if (res.biometryType === BiometryType.FACE_ID || res.biometryType === BiometryType.FACE_AUTHENTICATION) {
      label = "Face ID";
    } else if (res.biometryType === BiometryType.TOUCH_ID) {
      label = "Touch ID";
    } else if (res.biometryType === BiometryType.FINGERPRINT) {
      label = "Fingerprint";
    } else if (!res.isAvailable) {
      label = "None";
    }
    return {
      available: Boolean(res.isAvailable),
      label,
      biometryType: res.biometryType,
    };
  } catch {
    return { available: false, label: "None", biometryType: BiometryType.NONE };
  }
}

// The system Face ID / fingerprint sheet itself makes the app "inactive" and then "active" again.
// Without this marker the resume handler would lock the app right after every successful unlock.
const BIOMETRIC_PROMPT_SETTLE_MS = 1500;
let biometricPromptOpen = false;
let biometricPromptClosedAt = 0;

export function isBiometricPromptInFlight(): boolean {
  return biometricPromptOpen || Date.now() - biometricPromptClosedAt < BIOMETRIC_PROMPT_SETTLE_MS;
}

export async function verifyBiometricIdentity(options: {
  title: string;
  subtitle: string;
  reason: string;
}): Promise<boolean> {
  if (!isNativePlatform()) return true;
  biometricPromptOpen = true;
  try {
    await NativeBiometric.verifyIdentity({
      title: options.title,
      subtitle: options.subtitle,
      reason: options.reason,
      useFallback: true,
      maxAttempts: 3,
    });
    await hapticNotification("success");
    return true;
  } catch {
    await hapticNotification("error");
    return false;
  } finally {
    biometricPromptOpen = false;
    biometricPromptClosedAt = Date.now();
  }
}

export async function saveSecureToken(key: string, value: string): Promise<void> {
  if (!isNativePlatform()) return;
  try {
    await NativeBiometric.setData({
      key: `${SECURE_KEY_PREFIX}${key}`,
      value,
    });
  } catch {
    // Best-effort secure vault sync
  }
}

export async function getSecureToken(key: string): Promise<string | null> {
  if (!isNativePlatform()) return null;
  try {
    const res = await NativeBiometric.getData({
      key: `${SECURE_KEY_PREFIX}${key}`,
    });
    return res?.value ?? null;
  } catch {
    return null;
  }
}

export async function deleteSecureToken(key: string): Promise<void> {
  if (!isNativePlatform()) return;
  try {
    await NativeBiometric.deleteData({
      key: `${SECURE_KEY_PREFIX}${key}`,
    });
  } catch {
    // Ignore if already absent
  }
}

/* =========================================================================
 * SCREEN WAKE LOCK (Native KeepAwake + Web WakeLock API fallback)
 * ========================================================================= */
export async function setScreenWakeLock(enabled: boolean): Promise<boolean> {
  try {
    if (isNativePlatform()) {
      if (enabled) {
        await KeepAwake.keepAwake();
      } else {
        await KeepAwake.allowSleep();
      }
      return true;
    }
    if (typeof navigator !== "undefined" && "wakeLock" in navigator) {
      if (enabled) {
        webWakeLockSentinel = await navigator.wakeLock.request("screen");
      } else if (webWakeLockSentinel) {
        await webWakeLockSentinel.release();
        webWakeLockSentinel = null;
      }
      return true;
    }
  } catch {
    // Non-fatal
  }
  return false;
}

/* =========================================================================
 * NATIVE SHARE (Charts PNG & Signal Cards)
 * ========================================================================= */
export async function shareChartDataUrl(
  dataUrl: string,
  filename: string,
  title: string,
  text: string
): Promise<"native" | "web-share" | "download"> {
  await hapticImpact("medium");

  // 1) Native iOS / Android: write PNG to cache and launch native Share Sheet
  if (isNativePlatform()) {
    try {
      const base64 = dataUrl.includes(",") ? dataUrl.split(",")[1] : dataUrl;
      const saved = await Filesystem.writeFile({
        path: filename,
        data: base64,
        directory: Directory.Cache,
      });
      await Share.share({
        title,
        text,
        files: [saved.uri],
        dialogTitle: title,
      });
      return "native";
    } catch {
      // Fallback to text share if file share is cancelled/unsupported
    }
  }

  // 2) Mobile browsers with Web Share Files API
  if (typeof navigator !== "undefined" && typeof navigator.share === "function") {
    try {
      const res = await fetch(dataUrl);
      const blob = await res.blob();
      const file = new File([blob], filename, { type: "image/png" });
      if (navigator.canShare?.({ files: [file] })) {
        await navigator.share({ title, text, files: [file] });
        return "web-share";
      }
    } catch {
      // Fallback to download
    }
  }

  // 3) Desktop fallback download
  const a = document.createElement("a");
  a.href = dataUrl;
  a.download = filename;
  a.click();
  return "download";
}

/* =========================================================================
 * STATUS BAR, SPLASH SCREEN & ORIENTATION
 * ========================================================================= */
export async function configureNativeChrome(theme: "dark" | "light" = "dark"): Promise<void> {
  if (!isNativePlatform()) return;
  try {
    await StatusBar.setStyle({ style: theme === "light" ? Style.Light : Style.Dark });
    if (getMobilePlatform() === "android") {
      await StatusBar.setBackgroundColor({ color: theme === "light" ? "#F7F7F9" : "#0E1015" });
      await StatusBar.setOverlaysWebView({ overlay: true });
    }
  } catch {
    // Non-fatal
  }
}

export async function setStatusBarVisible(visible: boolean): Promise<void> {
  if (!isNativePlatform()) return;
  try {
    if (visible) {
      await StatusBar.show();
    } else {
      await StatusBar.hide();
    }
  } catch {
    // Non-fatal
  }
}

export async function hideNativeSplash(): Promise<void> {
  if (!isNativePlatform()) return;
  try {
    await SplashScreen.hide({ fadeOutDuration: 280 });
  } catch {
    // Non-fatal
  }
}

export async function setChartOrientation(mode: "landscape" | "unlock"): Promise<void> {
  if (!isNativePlatform()) return;
  try {
    if (mode === "landscape") {
      await ScreenOrientation.lock({ orientation: "landscape" });
    } else {
      await ScreenOrientation.unlock();
    }
  } catch {
    // Non-fatal
  }
}

/** Android convention: Back on the home screen sends the app to the background instead of doing nothing. */
export async function minimizeNativeApp(): Promise<void> {
  if (getMobilePlatform() !== "android") return;
  try {
    await App.minimizeApp();
  } catch {
    // Non-fatal
  }
}

/* =========================================================================
 * NETWORK STATUS & MONITORING
 * ========================================================================= */
export async function getInitialNetworkStatus(): Promise<{ connected: boolean; connectionType: string }> {
  try {
    if (isNativePlatform()) {
      const status = await Network.getStatus();
      return { connected: status.connected, connectionType: status.connectionType };
    }
  } catch {
    // fallback
  }
  return {
    connected: typeof navigator !== "undefined" ? navigator.onLine : true,
    connectionType: "wifi",
  };
}

export function subscribeNetworkChanges(
  onChange: (connected: boolean, connectionType: string) => void
): () => void {
  let nativeCleanup: (() => void) | null = null;

  if (isNativePlatform()) {
    Network.addListener("networkStatusChange", (status: ConnectionStatus) => {
      onChange(status.connected, status.connectionType);
    })
      .then((handle) => {
        nativeCleanup = () => {
          handle.remove().catch(() => {});
        };
      })
      .catch(() => {});
  }

  const onOnline = () => onChange(true, "wifi");
  const onOffline = () => onChange(false, "none");

  if (typeof window !== "undefined") {
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
  }

  return () => {
    nativeCleanup?.();
    if (typeof window !== "undefined") {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    }
  };
}

/* =========================================================================
 * PUSH NOTIFICATIONS (APNs + FCM)
 * ========================================================================= */
export async function getDeviceMetadata(): Promise<{
  platform: MobilePlatform;
  model: string;
  osVersion: string;
  appVersion: string;
}> {
  const platform = getMobilePlatform();
  if (!isNativePlatform()) {
    return {
      platform: "web",
      model: typeof navigator !== "undefined" ? navigator.userAgent.slice(0, 48) : "web",
      osVersion: "web",
      appVersion: "1.0.0",
    };
  }
  try {
    const [dev, info] = await Promise.all([Device.getInfo(), App.getInfo()]);
    return {
      platform,
      model: dev.model || platform,
      osVersion: dev.osVersion || "",
      appVersion: info.version || "1.0.0",
    };
  } catch {
    return { platform, model: platform, osVersion: "", appVersion: "1.0.0" };
  }
}

export async function registerNativePushNotifications(handlers: {
  onToken: (token: string) => void;
  onNotificationReceived: (notification: PushNotificationSchema) => void;
  onNotificationTapped: (action: ActionPerformed) => void;
  onError?: (err: string) => void;
}): Promise<boolean> {
  if (!isNativePlatform()) return false;
  try {
    let perm = await PushNotifications.checkPermissions();
    if (perm.receive === "prompt" || perm.receive === "prompt-with-rationale") {
      perm = await PushNotifications.requestPermissions();
    }
    if (perm.receive !== "granted") {
      handlers.onError?.("Permission denied");
      return false;
    }

    await PushNotifications.removeAllListeners();

    await PushNotifications.addListener("registration", (token: Token) => {
      handlers.onToken(token.value);
    });
    await PushNotifications.addListener("registrationError", (err) => {
      handlers.onError?.(err?.error || "Registration failed");
    });
    await PushNotifications.addListener("pushNotificationReceived", (notif) => {
      hapticNotification("warning").catch(() => {});
      handlers.onNotificationReceived(notif);
    });
    await PushNotifications.addListener("pushNotificationActionPerformed", (action) => {
      hapticImpact("light").catch(() => {});
      handlers.onNotificationTapped(action);
    });

    await PushNotifications.register();
    return true;
  } catch (err) {
    handlers.onError?.(err instanceof Error ? err.message : "Push unavailable");
    return false;
  }
}

/* =========================================================================
 * DEEP LINKS & APP LIFECYCLE
 * ========================================================================= */
export function parseDeepLinkUrl(rawUrl: string): ParsedDeepLink | null {
  try {
    const normalized = rawUrl.replace(/^forexsai:\/\//i, "https://www.forexsai.com/");
    const url = new URL(normalized);
    const pathname = url.pathname || "/";
    const symbol = url.searchParams.get("symbol") || undefined;
    const timeframe = url.searchParams.get("tf") || url.searchParams.get("timeframe") || undefined;

    if (pathname.startsWith("/aether") || pathname === "/chart") {
      const qs = new URLSearchParams();
      if (symbol) qs.set("symbol", symbol);
      if (timeframe) qs.set("tf", timeframe);
      const q = qs.toString();
      return { path: `/aether-studio${q ? `?${q}` : ""}`, symbol, timeframe };
    }
    return {
      path: `${pathname}${url.search}`,
      symbol,
      timeframe,
    };
  } catch {
    return null;
  }
}

export function subscribeNativeLifecycle(handlers: {
  onDeepLink: (link: ParsedDeepLink) => void;
  onAppStateChange: (isActive: boolean) => void;
  onAndroidBack?: () => void;
}): () => void {
  if (!isNativePlatform()) return () => {};
  const removers: Array<() => void> = [];

  App.addListener("appUrlOpen", (event) => {
    const parsed = parseDeepLinkUrl(event.url);
    if (parsed) handlers.onDeepLink(parsed);
  })
    .then((h) => removers.push(() => h.remove().catch(() => {})))
    .catch(() => {});

  App.addListener("appStateChange", ({ isActive }) => {
    handlers.onAppStateChange(isActive);
  })
    .then((h) => removers.push(() => h.remove().catch(() => {})))
    .catch(() => {});

  if (getMobilePlatform() === "android" && handlers.onAndroidBack) {
    App.addListener("backButton", () => {
      handlers.onAndroidBack?.();
    })
      .then((h) => removers.push(() => h.remove().catch(() => {})))
      .catch(() => {});
  }

  return () => {
    for (const r of removers) r();
  };
}
