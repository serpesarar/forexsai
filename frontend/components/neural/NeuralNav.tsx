"use client";

/**
 * Sitenin tek menüsü. Dört günlük iş görünür durur (piyasalar, görüşler, haberler, gemiler);
 * seyrek kullanılan araçlar "Araçlar" altında bir cümlelik açıklamayla bekler.
 * Telefonda bu başlıklar alttaki çubuğa iner, burada yalnız logo, `children` ve hesap kalır.
 */
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bell, Brain, CalendarDays, ChevronDown, Dna, Gauge, MessageCircle, Newspaper, ScanSearch } from "lucide-react";
import type { ReactNode } from "react";
import UserMenu from "@/components/UserMenu";
import { Logo } from "@/components/layout/Logo";
import { Menu, MenuLink } from "@/components/ui/Menu";
import { marketName, SIGNAL_PAGES } from "@/lib/market/names";
import { useNeuralLocale } from "./i18n";
import { useIsOwner } from "./OwnerGuard";

export type HomeViewMode = "chart" | "command";

const item = (active: boolean) =>
  `flex h-11 items-center gap-1 whitespace-nowrap rounded-full px-4 text-[15px] transition-colors ${
    active ? "bg-raised font-semibold text-ink" : "font-medium text-ink-2 hover:bg-raised/60 hover:text-ink"
  }`;

export default function NeuralNav({ children }: { children?: ReactNode } = {}) {
  const { locale, L } = useNeuralLocale();
  const pathname = usePathname() ?? "/";
  const isOwner = useIsOwner();
  const on = (...prefixes: string[]) => prefixes.some((p) => pathname.startsWith(p));
  const tr = locale === "tr";

  const signals = SIGNAL_PAGES.map((p) => ({ href: `/neural/${p.slug}`, title: marketName(p.symbol, tr) }));
  const tools = [
    { href: "/haber-akisi", icon: <Newspaper size={20} />, title: L("Haber akışı", "News stream"), note: L("Gelen haberler, en yenisi üstte", "Headlines as they arrive, newest first") },
    { href: "/calendar", icon: <CalendarDays size={20} />, title: L("Ekonomik takvim", "Economic calendar"), note: L("Bu hafta açıklanacak veriler", "Data releases due this week") },
    { href: "/alerts", icon: <Bell size={20} />, title: L("Fiyat alarmları", "Price alerts"), note: L("Kurduğun alarmlar", "The alerts you've set") },
    { href: "/mum-eslestirme", icon: <ScanSearch size={20} />, title: L("Benzer günler", "Similar days"), note: L("Bugüne benzeyen geçmiş hareketler", "Past moves that look like today") },
    { href: "/olasilik-motoru", icon: <Gauge size={20} />, title: L("Olasılıklar", "Probabilities"), note: L("Olası senaryolar ve ihtimalleri", "Possible scenarios and their odds") },
    { href: "/chat", icon: <MessageCircle size={20} />, title: L("Asistana sor", "Ask the assistant"), note: L("Piyasayı kendi cümlelerinle sor", "Ask about the market in your own words") },
    ...(isOwner
      ? [
          { href: "/evolution", icon: <Dna size={20} />, title: L("Evrim paneli", "Evolution panel"), note: L("Sistem haritası ve bekleyen işler", "System map and backlog") },
          { href: "/brain", icon: <Brain size={20} />, title: L("İkinci beyin", "Second brain"), note: L("Notlar ve bağlantılar", "Notes and links") },
        ]
      : []),
  ];

  return (
    <>
      <a href="#icerik" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[60] focus:rounded-full focus:bg-brand focus:px-5 focus:py-3 focus:font-semibold focus:text-canvas">
        {L("İçeriğe geç", "Skip to content")}
      </a>
      <nav aria-label={L("Ana menü", "Main menu")} className="sticky top-0 z-50 border-b border-line/[0.07] bg-canvas">
        <div className="mx-auto flex h-14 max-w-[1760px] items-center gap-2 px-3 md:h-16 md:gap-4 md:px-6">
          <Logo compact={Boolean(children)} />

          <div className="hidden items-center gap-1 md:flex">
            <Link href="/" aria-current={pathname === "/" ? "page" : undefined} className={item(pathname === "/")}>
              {L("Piyasalar", "Markets")}
            </Link>
            <Menu
              triggerClassName={item(on("/neural"))}
              trigger={(open) => <>{L("Görüşler", "Opinions")}<ChevronDown size={16} className={`transition-transform ${open ? "rotate-180" : ""}`} aria-hidden /></>}
            >
              {(close) => (
                <>
                  <p className="px-3 pb-2 pt-1 text-[13px] text-ink-2">{L("Altı modelin ne düşündüğünü gör", "See what the six models think")}</p>
                  {signals.map((s) => <MenuLink key={s.href} {...s} active={pathname === s.href} onClick={close} />)}
                </>
              )}
            </Menu>
            <Link href="/news-correlation" aria-current={on("/news-correlation") ? "page" : undefined} className={item(on("/news-correlation"))}>
              {L("Haberler", "News")}
            </Link>
            <Link href="/oil" aria-current={on("/oil") ? "page" : undefined} className={`${item(on("/oil"))} max-lg:hidden`}>
              {L("Gemi haritası", "Ship map")}
            </Link>
            <Menu
              panelClassName="w-80"
              triggerClassName={item(tools.some((t) => on(t.href)))}
              trigger={(open) => <>{L("Araçlar", "Tools")}<ChevronDown size={16} className={`transition-transform ${open ? "rotate-180" : ""}`} aria-hidden /></>}
            >
              {(close) => tools.map((t) => <MenuLink key={t.href} {...t} active={on(t.href)} onClick={close} />)}
            </Menu>
          </div>

          <div className="flex min-w-0 flex-1 items-center justify-center md:justify-end">{children}</div>
          <UserMenu />
        </div>
      </nav>
    </>
  );
}
