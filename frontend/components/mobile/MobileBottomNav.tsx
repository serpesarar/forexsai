"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, CandlestickChart, LayoutGrid, Newspaper, User } from "lucide-react";
import { useI18nStore } from "@/lib/i18n/store";
import { hapticSelection } from "@/lib/mobile/nativeBridge";
import { useMobileStore } from "@/lib/mobile/mobileStore";
import { MOBILE_I18N } from "./i18n";

const HIDDEN_PREFIXES = ["/login", "/signup", "/forgot-password", "/reset-password", "/welcome"];

export function MobileBottomNav() {
  const pathname = usePathname() || "/";
  const locale = useI18nStore((s) => s.locale);
  const lang = locale === "en" ? "en" : "tr";
  const t = MOBILE_I18N[lang].tabs;
  const { landscapeCinema, chartFullscreen, unreadBadgeCount, clearUnreadBadge } = useMobileStore();

  if (landscapeCinema || chartFullscreen) return null;
  if (HIDDEN_PREFIXES.some((prefix) => pathname.startsWith(prefix))) return null;

  const items = [
    {
      key: "markets",
      href: "/",
      label: t.markets,
      icon: LayoutGrid,
      active: pathname === "/",
      primary: false,
      badge: 0,
    },
    {
      key: "signals",
      href: "/neural/ndx",
      label: t.signals,
      icon: Activity,
      active: pathname.startsWith("/neural") || pathname.startsWith("/olasilik-motoru"),
      primary: false,
      badge: 0,
    },
    {
      key: "aether",
      href: "/aether-studio",
      label: t.aether,
      icon: CandlestickChart,
      active: pathname.startsWith("/aether-studio"),
      primary: true,
      badge: 0,
    },
    {
      key: "news",
      href: "/haber-akisi",
      label: t.news,
      icon: Newspaper,
      active: pathname.startsWith("/haber-akisi") || pathname.startsWith("/news-correlation"),
      primary: false,
      badge: 0,
    },
    {
      key: "account",
      href: "/account",
      label: t.account,
      icon: User,
      active: pathname.startsWith("/account") || pathname.startsWith("/alerts"),
      primary: false,
      badge: unreadBadgeCount,
    },
  ];

  return (
    <nav
      aria-label="Mobile Navigation"
      className="md:hidden fixed inset-x-0 bottom-0 z-40 border-t border-white/[0.09] bg-canvas/[0.96] backdrop-blur-2xl pb-[env(safe-area-inset-bottom)]"
    >
      <div className="grid grid-cols-5 h-[54px] items-center px-1">
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.key}
              href={item.href}
              onClick={() => {
                hapticSelection().catch(() => {});
                if (item.key === "account" && unreadBadgeCount > 0) {
                  clearUnreadBadge();
                }
              }}
              className="relative flex flex-col items-center justify-center gap-0.5 py-1 rounded-lg transition-all active:scale-95"
            >
              {item.primary ? (
                <div
                  className={`flex items-center justify-center w-9 h-6 rounded-[7px] border transition-all ${
                    item.active
                      ? "border-[#2ED49A]/60 bg-gradient-to-b from-[#2ED49A]/25 to-[#2ED49A]/10 text-[#2ED49A] shadow-[inset_0_1px_0_rgba(255,255,255,0.22),0_2px_10px_rgba(46,212,154,0.2)]"
                      : "border-white/[0.12] bg-gradient-to-b from-[#252934] to-[#181B23] text-ink shadow-[inset_0_1px_0_rgba(255,255,255,0.14)]"
                  }`}
                >
                  <Icon className="w-[15px] h-[15px]" strokeWidth={2} />
                </div>
              ) : (
                <div className="relative flex items-center justify-center w-7 h-5">
                  <Icon
                    className={`w-[17px] h-[17px] transition-colors ${
                      item.active ? "text-[#F0B44C]" : "text-ink-3"
                    }`}
                    strokeWidth={item.active ? 2.1 : 1.7}
                  />
                  {item.badge > 0 && (
                    <span className="absolute -top-0.5 -right-1 min-w-[14px] h-[14px] px-1 rounded-full bg-[#FF5C6C] text-white text-[8.5px] font-bold flex items-center justify-center">
                      {item.badge > 9 ? "9+" : item.badge}
                    </span>
                  )}
                </div>
              )}
              <span
                className={`text-[9.5px] font-medium tracking-[0.01em] transition-colors ${
                  item.active ? "text-ink" : "text-ink-3"
                }`}
              >
                {item.label}
              </span>
              {item.active && !item.primary && (
                <span className="absolute top-0 w-4 h-[2px] rounded-full bg-[#F0B44C] shadow-[0_0_8px_rgba(240,180,76,0.65)]" />
              )}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
