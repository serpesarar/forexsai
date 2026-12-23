"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Bell, CheckCircle2, RefreshCw, WifiOff, X } from "lucide-react";
import { useI18nStore } from "@/lib/i18n/store";
import { useMobileStore } from "@/lib/mobile/mobileStore";
import { hapticImpact } from "@/lib/mobile/nativeBridge";
import { MOBILE_I18N } from "./i18n";

interface MobileOfflineBannerProps {
  onRetry: () => void;
}

export function MobileOfflineBanner({ onRetry }: MobileOfflineBannerProps) {
  const router = useRouter();
  const locale = useI18nStore((s) => s.locale);
  const lang = locale === "en" ? "en" : "tr";
  const t = MOBILE_I18N[lang];
  const {
    isOnline,
    justReconnected,
    clearJustReconnected,
    activeBanner,
    dismissInAppBanner,
  } = useMobileStore();

  useEffect(() => {
    if (!justReconnected) return;
    const timer = setTimeout(() => clearJustReconnected(), 2600);
    return () => clearTimeout(timer);
  }, [justReconnected, clearJustReconnected]);

  useEffect(() => {
    if (!activeBanner) return;
    const timer = setTimeout(() => dismissInAppBanner(), 6500);
    return () => clearTimeout(timer);
  }, [activeBanner, dismissInAppBanner]);

  return (
    <div className="fixed inset-x-0 top-[calc(env(safe-area-inset-top)+8px)] z-[85] pointer-events-none flex flex-col items-center gap-2 px-3">
      {/* Offline Warning Banner */}
      {!isOnline && (
        <div className="pointer-events-auto w-full max-w-md rounded-2xl border border-warn/35 bg-panel/95 backdrop-blur-xl px-3.5 py-2.5 shadow-xl flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-xl bg-warn/15 flex items-center justify-center shrink-0">
              <WifiOff className="w-4 h-4 text-warn" />
            </div>
            <div className="min-w-0">
              <div className="text-[12.5px] font-semibold text-ink leading-tight">
                {t.offline.title}
              </div>
              <div className="text-[11px] text-ink-2 truncate">
                {t.offline.subtitle}
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => {
              hapticImpact("light").catch(() => {});
              onRetry();
            }}
            className="shrink-0 h-8 px-3 rounded-lg bg-white/[0.07] hover:bg-white/[0.12] text-[11.5px] font-medium text-ink flex items-center gap-1.5 cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>{t.offline.retry}</span>
          </button>
        </div>
      )}

      {/* Reconnected Pill */}
      {isOnline && justReconnected && (
        <div className="pointer-events-auto rounded-full border border-up/35 bg-panel/95 backdrop-blur-xl px-4 py-1.5 shadow-lg flex items-center gap-2 text-[12px] font-medium text-up">
          <CheckCircle2 className="w-3.5 h-3.5" />
          <span>{t.offline.reconnected}</span>
        </div>
      )}

      {/* Foreground Native Push Notification Banner */}
      {activeBanner && (
        <div className="pointer-events-auto w-full max-w-md rounded-2xl border border-info/35 bg-panel/95 backdrop-blur-xl p-3.5 shadow-[0_14px_38px_rgba(0,0,0,0.55)]">
          <div className="flex items-start justify-between gap-2.5">
            <div className="flex items-start gap-2.5 min-w-0">
              <div className="w-8 h-8 rounded-xl bg-info/15 flex items-center justify-center shrink-0 mt-0.5">
                <Bell className="w-4 h-4 text-info" />
              </div>
              <div className="min-w-0">
                <div className="text-[13px] font-semibold text-ink leading-snug">
                  {activeBanner.title}
                </div>
                <p className="mt-0.5 text-[12px] text-ink-2 leading-snug line-clamp-2">
                  {activeBanner.body}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={dismissInAppBanner}
              aria-label={t.pushBanner.dismiss}
              className="p-1 text-ink-3 hover:text-ink cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          {activeBanner.symbol && (
            <div className="mt-2.5 flex justify-end">
              <button
                type="button"
                onClick={() => {
                  hapticImpact("light").catch(() => {});
                  const qs = new URLSearchParams();
                  if (activeBanner.symbol) qs.set("symbol", activeBanner.symbol);
                  if (activeBanner.timeframe) qs.set("tf", activeBanner.timeframe);
                  dismissInAppBanner();
                  router.push(`/aether-studio?${qs.toString()}`);
                }}
                className="px-3 py-1.5 rounded-lg bg-info/[0.18] border border-info/35 text-[11.5px] font-semibold text-info cursor-pointer"
              >
                {t.pushBanner.openChart} ({activeBanner.symbol})
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
