"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Bell, CandlestickChart, MessagesSquare, Newspaper, UserRound } from "lucide-react";
import { useI18nStore } from "@/lib/i18n/store";
import { hapticSelection } from "@/lib/mobile/nativeBridge";
import { useMobileStore } from "@/lib/mobile/mobileStore";
import { signalSlug } from "@/lib/market/names";
import { MOBILE_I18N } from "./i18n";

const HIDDEN_PREFIXES = ["/login", "/signup", "/forgot-password", "/reset-password", "/verify-email", "/welcome", "/about", "/blog", "/careers", "/demo", "/features", "/pricing", "/privacy", "/risk", "/sai", "/terms"];

/** Grafikte en son bakılan piyasanın görüş sayfası; yoksa Nasdaq. */
function lastOpinionPage(): string {
  try {
    const saved = JSON.parse(localStorage.getItem("forexsai_home_workspace_v1") ?? "{}");
    return `/neural/${signalSlug(saved.activeSymbol) ?? "ndx"}`;
  } catch {
    return "/neural/ndx";
  }
}

export function MobileBottomNav() {
  const router = useRouter();
  const pathname = usePathname() || "/";
  const locale = useI18nStore((s) => s.locale);
  const t = MOBILE_I18N[locale === "en" ? "en" : "tr"].tabs;
  const { landscapeCinema, chartFullscreen, unreadBadgeCount, clearUnreadBadge } = useMobileStore();

  if (landscapeCinema || chartFullscreen) return null;
  if (HIDDEN_PREFIXES.some((prefix) => pathname.startsWith(prefix))) return null;

  const on = (...prefixes: string[]) => prefixes.some((p) => pathname.startsWith(p));
  const items = [
    { href: "/", label: t.markets, icon: CandlestickChart, active: pathname === "/" || on("/aether-studio") },
    { href: "/neural/ndx", label: t.signals, icon: MessagesSquare, active: on("/neural", "/olasilik-motoru") },
    { href: "/haber-akisi", label: t.news, icon: Newspaper, active: on("/haber-akisi", "/news-correlation") },
    { href: "/alerts", label: t.alerts, icon: Bell, active: on("/alerts"), badge: unreadBadgeCount },
    { href: "/account", label: t.account, icon: UserRound, active: on("/account") },
  ];

  return (
    <nav
      aria-label={t.navLabel}
      className="fixed inset-x-0 bottom-0 z-40 border-t border-line/[0.08] bg-canvas pb-[env(safe-area-inset-bottom)] md:hidden"
    >
      <div className="grid h-[68px] grid-cols-5 items-center px-1">
        {items.map(({ href, label, icon: Icon, active, badge = 0 }) => (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            onClick={(e) => {
              hapticSelection().catch(() => {});
              if (badge > 0) clearUnreadBadge();
              const opinions = href.startsWith("/neural");
              if (pathname === href || (opinions && pathname.startsWith("/neural"))) {
                // Zaten bu sekmedeysen dokunmak sayfanın başına götürür
                e.preventDefault();
                window.scrollTo({ top: 0, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
              } else if (opinions && !e.metaKey && !e.ctrlKey) {
                e.preventDefault();
                router.push(lastOpinionPage());
              }
            }}
            className={`flex h-full flex-col items-center justify-center gap-1 text-xs ${active ? "font-semibold text-ink" : "font-medium text-ink-2"}`}
          >
            {/* Seçili sekme mum alevi gibi dolar: renk, zemin ve yazı ağırlığı birlikte değişir */}
            <span className={`relative flex h-8 w-14 items-center justify-center rounded-full transition-colors ${active ? "bg-brand text-canvas" : ""}`}>
              <Icon size={22} strokeWidth={active ? 2.2 : 1.8} aria-hidden />
              {badge > 0 && (
                <span className="absolute -top-1 right-1 flex h-5 min-w-[20px] items-center justify-center rounded-full bg-ink px-1 text-xs font-bold text-canvas">
                  {badge > 9 ? "9+" : badge}
                </span>
              )}
            </span>
            {label}
          </Link>
        ))}
      </div>
    </nav>
  );
}
