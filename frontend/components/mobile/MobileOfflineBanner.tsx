"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Bell, CheckCircle2, RefreshCw, WifiOff, X } from "lucide-react";
import { useI18nStore } from "@/lib/i18n/store";
import { useMobileStore } from "@/lib/mobile/mobileStore";
import { hapticImpact } from "@/lib/mobile/nativeBridge";
import { marketName } from "@/lib/market/names";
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
        <div className="pointer-events-auto w-full max-w-md rounded-3xl border border-warn/35 bg-panel/95 backdrop-blur-xl px-4 py-3 shadow-xl flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-10 h-10 rounded-full bg-warn/15 flex items-center justify-center shrink-0">
              <WifiOff className="w-5 h-5 text-warn" />
            </div>
            <div className="min-w-0">
              <div className="text-[15px] font-semibold text-ink leading-tight">
                {t.offline.title}
              </div>
              <div className="mt-0.5 text-[14px] text-ink-2 leading-snug">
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
            className="shrink-0 h-11 px-4 rounded-full bg-white/[0.07] hover:bg-white/[0.12] text-[14px] font-medium text-ink flex items-center gap-1.5 cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>{t.offline.retry}</span>
          </button>
        </div>
      )}

      {/* Reconnected Pill */}
      {isOnline && justReconnected && (
        <div className="pointer-events-auto rounded-full border border-up/35 bg-panel/95 backdrop-blur-xl px-4 py-2 shadow-lg flex items-center gap-2 text-[14px] font-medium text-up">
          <CheckCircle2 className="w-3.5 h-3.5" />
          <span>{t.offline.reconnected}</span>
        </div>
      )}

      {/* Foreground Native Push Notification Banner */}
      {activeBanner && (
        <div className="pointer-events-auto w-full max-w-md rounded-3xl border border-info/35 bg-panel/95 backdrop-blur-xl p-4 shadow-[0_14px_38px_rgba(0,0,0,0.55)]">
          <div className="flex items-start justify-between gap-2.5">
            <div className="flex items-start gap-2.5 min-w-0">
              <div className="w-10 h-10 rounded-full bg-info/15 flex items-center justify-center shrink-0 mt-0.5">
                <Bell className="w-5 h-5 text-info" />
              </div>
              <div className="min-w-0">
                <div className="text-[15px] font-semibold text-ink leading-snug">
                  {activeBanner.title}
                </div>
                <p className="mt-0.5 text-[14px] text-ink-2 leading-snug line-clamp-2">
                  {activeBanner.body}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={dismissInAppBanner}
              aria-label={t.pushBanner.dismiss}
              className="-mr-2 -mt-2 grid h-11 w-11 shrink-0 place-items-center rounded-full text-ink-3 hover:text-ink cursor-pointer"
            >
              <X className="w-5 h-5" />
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
                className="h-11 px-5 rounded-full bg-brand text-canvas text-[14px] font-semibold cursor-pointer"
              >
                {t.pushBanner.openChart} ({marketName(activeBanner.symbol, lang === "tr")})
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
