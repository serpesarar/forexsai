"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { MobilePlatform } from "./nativeBridge";

export interface PushPreferences {
  enabled: boolean;
  symbols: string[];
  aiSignals: boolean;
  priceAlerts: boolean;
  highImpactNews: boolean;
  quietHoursEnabled: boolean;
  quietStart: string;
  quietEnd: string;
}

export interface InAppNotificationBanner {
  id: string;
  title: string;
  body: string;
  symbol?: string;
  timeframe?: string;
  receivedAt: number;
}

interface MobileState {
  // Runtime environment
  platform: MobilePlatform;
  isNative: boolean;
  isOnline: boolean;
  connectionType: string;
  lastOnlineAt: number | null;
  justReconnected: boolean;

  // User-configured hardware preferences
  biometricLockEnabled: boolean;
  isLocked: boolean;
  hapticsEnabled: boolean;
  keepAwakeEnabled: boolean;
  landscapeCinema: boolean;
  chartFullscreen: boolean;
  disclaimerAccepted: boolean;

  // Push notifications
  pushToken: string | null;
  pushPermission: "unknown" | "granted" | "denied";
  pushPreferences: PushPreferences;
  unreadBadgeCount: number;
  activeBanner: InAppNotificationBanner | null;

  // Actions
  setRuntimeInfo: (isNative: boolean, platform: MobilePlatform) => void;
  setNetworkStatus: (isOnline: boolean, connectionType: string) => void;
  clearJustReconnected: () => void;
  setBiometricLockEnabled: (enabled: boolean) => void;
  setLocked: (locked: boolean) => void;
  setHapticsEnabled: (enabled: boolean) => void;
  setKeepAwakeEnabled: (enabled: boolean) => void;
  setLandscapeCinema: (active: boolean) => void;
  setChartFullscreen: (active: boolean) => void;
  setDisclaimerAccepted: (accepted: boolean) => void;
  setPushToken: (token: string | null) => void;
  setPushPermission: (status: "unknown" | "granted" | "denied") => void;
  updatePushPreferences: (partial: Partial<PushPreferences>) => void;
  showInAppBanner: (banner: InAppNotificationBanner) => void;
  dismissInAppBanner: () => void;
  clearUnreadBadge: () => void;
}

const DEFAULT_PUSH_PREFS: PushPreferences = {
  enabled: false,
  symbols: ["NDX.INDX", "XAUUSD", "GDAXI.INDX", "USOIL.FOREX"],
  aiSignals: true,
  priceAlerts: true,
  highImpactNews: true,
  quietHoursEnabled: false,
  quietStart: "23:00",
  quietEnd: "07:00",
};

export const useMobileStore = create<MobileState>()(
  persist(
    (set, get) => ({
      platform: "web",
      isNative: false,
      isOnline: true,
      connectionType: "wifi",
      lastOnlineAt: null,
      justReconnected: false,

      biometricLockEnabled: false,
      isLocked: false,
      hapticsEnabled: true,
      keepAwakeEnabled: false,
      landscapeCinema: false,
      chartFullscreen: false,
      disclaimerAccepted: false,

      pushToken: null,
      pushPermission: "unknown",
      pushPreferences: DEFAULT_PUSH_PREFS,
      unreadBadgeCount: 0,
      activeBanner: null,

      setRuntimeInfo: (isNative, platform) => set({ isNative, platform }),
      setNetworkStatus: (isOnline, connectionType) => {
        const wasOffline = !get().isOnline;
        set({
          isOnline,
          connectionType,
          lastOnlineAt: isOnline ? Date.now() : get().lastOnlineAt,
          justReconnected: isOnline && wasOffline,
        });
      },
      clearJustReconnected: () => set({ justReconnected: false }),
      setBiometricLockEnabled: (biometricLockEnabled) =>
        set({ biometricLockEnabled, isLocked: biometricLockEnabled ? get().isLocked : false }),
      setLocked: (isLocked) => set({ isLocked }),
      setHapticsEnabled: (hapticsEnabled) => set({ hapticsEnabled }),
      setKeepAwakeEnabled: (keepAwakeEnabled) => set({ keepAwakeEnabled }),
      setLandscapeCinema: (landscapeCinema) => set({ landscapeCinema }),
      setChartFullscreen: (chartFullscreen) => set({ chartFullscreen }),
      setDisclaimerAccepted: (disclaimerAccepted) => set({ disclaimerAccepted }),
      setPushToken: (pushToken) => set({ pushToken }),
      setPushPermission: (pushPermission) => set({ pushPermission }),
      updatePushPreferences: (partial) =>
        set({ pushPreferences: { ...get().pushPreferences, ...partial } }),
      showInAppBanner: (activeBanner) =>
        set({ activeBanner, unreadBadgeCount: get().unreadBadgeCount + 1 }),
      dismissInAppBanner: () => set({ activeBanner: null }),
      clearUnreadBadge: () => set({ unreadBadgeCount: 0 }),
    }),
    {
      name: "forexsai-mobile-prefs-v1",
      partialize: (state) => ({
        biometricLockEnabled: state.biometricLockEnabled,
        hapticsEnabled: state.hapticsEnabled,
        keepAwakeEnabled: state.keepAwakeEnabled,
        disclaimerAccepted: state.disclaimerAccepted,
        pushToken: state.pushToken,
        pushPermission: state.pushPermission,
        pushPreferences: state.pushPreferences,
      }),
    }
  )
);
