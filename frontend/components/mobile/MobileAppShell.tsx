"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { useI18nStore } from "@/lib/i18n/store";
import { useAuthStore } from "@/lib/auth/store";
import {
  configureNativeChrome,
  deleteSecureToken,
  getInitialNetworkStatus,
  getMobilePlatform,
  hapticImpact,
  hapticNotification,
  hideNativeSplash,
  isBiometricPromptInFlight,
  isNativePlatform,
  minimizeNativeApp,
  registerNativePushNotifications,
  saveSecureToken,
  setHapticsAllowed,
  setScreenWakeLock,
  subscribeNativeLifecycle,
  subscribeNetworkChanges,
} from "@/lib/mobile/nativeBridge";
import { useMobileStore } from "@/lib/mobile/mobileStore";
import { registerMobilePushToken } from "@/lib/mobile/pushApi";
import NeuralNav from "@/components/neural/NeuralNav";
import { MobileBottomNav } from "./MobileBottomNav";
import { BiometricLockOverlay } from "./BiometricLockOverlay";
import { MobileOfflineBanner } from "./MobileOfflineBanner";
import { MOBILE_I18N } from "./i18n";

/** Tanıtım ve giriş sayfalarının kendi başlığı var; ana ekran menüye görünüm düğmesini ekler, grafik stüdyosu tam ekrandır. */
const OWN_HEADER = ["/welcome", "/about", "/blog", "/careers", "/demo", "/features", "/pricing", "/privacy", "/risk", "/sai", "/terms", "/login", "/signup", "/forgot-password", "/reset-password", "/verify-email", "/aether-studio"];

export function MobileAppShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname() || "/";
  const queryClient = useQueryClient();
  const locale = useI18nStore((s) => s.locale);
  const lang = locale === "en" ? "en" : "tr";
  const tPull = MOBILE_I18N[lang].pullRefresh;

  const authToken = useAuthStore((s) => s.token);
  const authHydrated = useAuthStore((s) => s._hasHydrated);
  const {
    biometricLockEnabled,
    setLocked,
    hapticsEnabled,
    keepAwakeEnabled,
    landscapeCinema,
    chartFullscreen,
    pushPreferences,
    setRuntimeInfo,
    setNetworkStatus,
    setPushToken,
    setPushPermission,
    showInAppBanner,
  } = useMobileStore();

  // Pull-to-refresh state (disabled on interactive canvas route /aether-studio)
  const [pullDistance, setPullDistance] = useState(0);
  const [refreshing, setRefreshing] = useState(false);
  const pullStartYRef = useRef<number | null>(null);
  const pullReadyRef = useRef(false);

  const isCanvasRoute = pathname.startsWith("/aether-studio");
  const showNav = pathname !== "/" && !OWN_HEADER.some((p) => pathname.startsWith(p));

  // 1) Bootstrap native chrome, splash, network, haptics, wake lock
  useEffect(() => {
    const native = isNativePlatform();
    const platform = getMobilePlatform();
    setRuntimeInfo(native, platform);
    setHapticsAllowed(hapticsEnabled);

    if (native) {
      document.documentElement.classList.add("native-app", `platform-${platform}`);
      configureNativeChrome("dark").catch(() => {});
      const splashTimer = setTimeout(() => {
        hideNativeSplash().catch(() => {});
      }, 220);

      // Trigger biometric lock immediately on cold start if enabled
      if (biometricLockEnabled) {
        setLocked(true);
      }

      return () => clearTimeout(splashTimer);
    }
  }, []);

  // Sync haptics & wake lock toggles dynamically
  useEffect(() => {
    setHapticsAllowed(hapticsEnabled);
  }, [hapticsEnabled]);

  useEffect(() => {
    setScreenWakeLock(keepAwakeEnabled).catch(() => {});
  }, [keepAwakeEnabled]);

  // Sync auth token into native Keychain / Keystore when authenticated
  useEffect(() => {
    if (!isNativePlatform() || !authHydrated) return;
    if (authToken) {
      saveSecureToken("auth_token", authToken).catch(() => {});
    } else {
      // Signing out must not leave the session behind in the device vault
      deleteSecureToken("auth_token").catch(() => {});
    }
  }, [authToken, authHydrated]);

  // 2) Network monitoring (Native + Web)
  useEffect(() => {
    getInitialNetworkStatus().then(({ connected, connectionType }) => {
      setNetworkStatus(connected, connectionType);
    });

    return subscribeNetworkChanges((connected, connectionType) => {
      setNetworkStatus(connected, connectionType);
      if (connected) {
        queryClient.invalidateQueries();
      }
    });
  }, [queryClient, setNetworkStatus]);

  // 3) Native Lifecycle: Deep Links, App Resume, Android Back Button
  useEffect(() => {
    return subscribeNativeLifecycle({
      onDeepLink: (link) => {
        if (link.path) {
          router.push(link.path);
        }
      },
      onAppStateChange: (isActive) => {
        if (isActive) {
          queryClient.invalidateQueries();
          if (useMobileStore.getState().biometricLockEnabled && !isBiometricPromptInFlight()) {
            setLocked(true);
          }
        }
      },
      onAndroidBack: () => {
        if (typeof window !== "undefined") {
          const ev = new CustomEvent("forexsai:android-back", { cancelable: true });
          window.dispatchEvent(ev);
          if (ev.defaultPrevented) return;
          // Açık bir pencere ya da menü varsa geri tuşu sayfayı değil onu kapatır
          if (document.querySelector('[role="dialog"], [aria-expanded="true"][aria-controls]')) {
            document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
            return;
          }
        }
        if (pathname === "/") {
          minimizeNativeApp().catch(() => {});
        } else if (window.history.length > 1) {
          router.back();
        } else {
          router.replace("/");
        }
      },
    });
  }, [pathname, queryClient, router, setLocked]);

  // 4) Auto-register Push Notifications when previously enabled by user
  useEffect(() => {
    if (!isNativePlatform() || !pushPreferences.enabled) return;
    registerNativePushNotifications({
      onToken: (token) => {
        setPushToken(token);
        setPushPermission("granted");
        registerMobilePushToken(token, useMobileStore.getState().pushPreferences).catch(() => {});
      },
      onNotificationReceived: (notif) => {
        showInAppBanner({
          id: notif.id || String(Date.now()),
          title: notif.title || "ForexSAI",
          body: notif.body || "",
          symbol: notif.data?.symbol,
          timeframe: notif.data?.timeframe,
          receivedAt: Date.now(),
        });
      },
      onNotificationTapped: (action) => {
        const sym = action.notification?.data?.symbol;
        const tf = action.notification?.data?.timeframe;
        if (sym) {
          router.push(
            `/aether-studio?symbol=${encodeURIComponent(sym)}${tf ? `&tf=${encodeURIComponent(tf)}` : ""}`
          );
        } else {
          router.push("/alerts");
        }
      },
    }).catch(() => {});
  }, [pushPreferences.enabled, router, setPushPermission, setPushToken, showInAppBanner]);

  // 5) Tactile Pull-to-Refresh for mobile scroll pages
  const triggerRefresh = useCallback(async () => {
    setRefreshing(true);
    await hapticNotification("success");
    await queryClient.invalidateQueries();
    setTimeout(() => {
      setRefreshing(false);
      setPullDistance(0);
    }, 650);
  }, [queryClient]);

  const handleTouchStart = (e: React.TouchEvent<HTMLDivElement>) => {
    if (isCanvasRoute || chartFullscreen || landscapeCinema || refreshing || e.touches.length !== 1) return;
    // Never hijack touches originating inside interactive chart workspaces, sliders, or dialogs
    const target = e.target as HTMLElement | null;
    if (target?.closest?.("canvas, [data-aether-interactive='true'], [role='dialog'], [role='slider']")) {
      pullStartYRef.current = null;
      return;
    }
    if (typeof window !== "undefined" && window.scrollY <= 2) {
      pullStartYRef.current = e.touches[0].clientY;
      pullReadyRef.current = false;
    } else {
      pullStartYRef.current = null;
    }
  };

  const handleTouchMove = (e: React.TouchEvent<HTMLDivElement>) => {
    if (pullStartYRef.current === null || isCanvasRoute || chartFullscreen || landscapeCinema || refreshing) return;
    const dy = e.touches[0].clientY - pullStartYRef.current;
    if (dy > 8 && window.scrollY <= 2) {
      const damped = Math.min(84, (dy - 8) * 0.45);
      setPullDistance(damped);
      if (damped >= 56 && !pullReadyRef.current) {
        pullReadyRef.current = true;
        hapticImpact("light").catch(() => {});
      } else if (damped < 56) {
        pullReadyRef.current = false;
      }
    } else {
      setPullDistance(0);
    }
  };

  const handleTouchEnd = () => {
    if (pullStartYRef.current === null) return;
    pullStartYRef.current = null;
    if (pullReadyRef.current) {
      pullReadyRef.current = false;
      triggerRefresh();
    } else {
      setPullDistance(0);
    }
  };

  const showBottomPadding = !isCanvasRoute && !landscapeCinema && !chartFullscreen;

  return (
    <div
      onTouchStart={handleTouchStart}
      onTouchMove={handleTouchMove}
      onTouchEnd={handleTouchEnd}
      className={showBottomPadding ? "pb-[68px] md:pb-0" : ""}
    >
      {/* Tactile Pull-to-Refresh Pill */}
      {(pullDistance > 6 || refreshing) && !isCanvasRoute && (
        <div
          style={{
            transform: `translateY(${refreshing ? 12 : Math.max(0, pullDistance - 44)}px)`,
          }}
          className="md:hidden fixed inset-x-0 top-[env(safe-area-inset-top)] z-[70] flex justify-center pointer-events-none transition-transform duration-150"
        >
          <div className="rounded-full border border-white/[0.1] bg-panel/95 backdrop-blur-xl px-3.5 py-1.5 shadow-xl flex items-center gap-2 text-[14px] font-medium text-ink">
            <RefreshCw
              className={`w-3.5 h-3.5 text-info ${refreshing ? "animate-spin" : ""}`}
            />
            <span>
              {refreshing
                ? tPull.refreshing
                : pullDistance >= 56
                ? tPull.release
                : tPull.pulling}
            </span>
          </div>
        </div>
      )}

      {/* Offline & Foreground Push Banner */}
      <MobileOfflineBanner onRetry={() => queryClient.invalidateQueries()} />

      {/* Face ID / Biometric Lock Screen */}
      <BiometricLockOverlay />

      {showNav && <NeuralNav />}
      {showNav ? <div id="icerik" tabIndex={-1} className="outline-none">{children}</div> : children}

      {/* Institutional Mobile Bottom Navigation */}
      <MobileBottomNav />
    </div>
  );
}
