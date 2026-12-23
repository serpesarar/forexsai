"use client";

import Link from "next/link";
import { Brain, Dna, Gauge, Layers, Newspaper, ScanSearch } from "lucide-react";

import { DashboardIcon, TradingIcon, AnalysisIcon, SignalsIcon, ForexsAILogoIcon } from "./ui/CustomIcons";
import { LanguageSwitcher } from "./LanguageSwitcher";
import { useI18n } from "@/lib/i18n";

interface SharedNavHeaderProps {
  activePage: "dashboard" | "trading" | "analysis" | "signals" | "evolution" | "similarity" | "newsfeed" | "probability" | "aether" | "brain";
  /** Content rendered in center of top row (e.g. market tickers) */
  centerContent?: React.ReactNode;
  /** Content rendered on right side of top row (e.g. theme toggle, auto-refresh, user menu) */
  rightContent?: React.ReactNode;
  /** Content rendered on right side of bottom nav row (e.g. CTA button) */
  bottomRightContent?: React.ReactNode;
}

export default function SharedNavHeader({ activePage, centerContent, rightContent, bottomRightContent }: SharedNavHeaderProps) {
  const { t } = useI18n();
  const navItems = [
    { href: "/", key: "dashboard" as const, label: "Dashboard", icon: DashboardIcon, iconColor: "text-blue-400" },
    { href: "/trading", key: "trading" as const, label: "AI Trading", icon: TradingIcon, iconColor: "text-purple-400" },
    { href: "/analysis", key: "analysis" as const, label: "Analysis", icon: AnalysisIcon, iconColor: "text-amber-400" },
    { href: "/signals", key: "signals" as const, label: "Detailed Signals", icon: SignalsIcon, iconColor: "text-red-400" },
    { href: "/evolution", key: "evolution" as const, label: "Evrim", icon: Dna, iconColor: "text-emerald-400" },
    { href: "/brain", key: "brain" as const, label: t("SecondBrain.navLabel") !== "SecondBrain.navLabel" ? t("SecondBrain.navLabel") : "Second Brain", icon: Brain, iconColor: "text-info" },
    { href: "/mum-eslestirme", key: "similarity" as const, label: "Mum Eşleştirme", icon: ScanSearch, iconColor: "text-teal-400" },
    { href: "/haber-akisi", key: "newsfeed" as const, label: "Haber Akışı", icon: Newspaper, iconColor: "text-sky-400" },
    { href: "/olasilik-motoru", key: "probability" as const, label: "Olasılık Motoru", icon: Gauge, iconColor: "text-orange-400" },
    { href: "/aether-studio", key: "aether" as const, label: "Aether Studio", icon: Layers, iconColor: "text-cyan-400" },
  ];

  return (
    <header className="sticky top-0 z-50">
      {/* Background Container with Glassmorphism */}
      <div className="absolute inset-0 bg-slate-950/80 backdrop-blur-xl border-b border-white/5 shadow-2xl" />

      {/* Neon Mesh Gradients */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-[-50%] left-[10%] w-[500px] h-[500px] bg-blue-600/20 rounded-full blur-[120px] opacity-70" />
        <div className="absolute top-[-50%] right-[10%] w-[400px] h-[400px] bg-purple-600/20 rounded-full blur-[100px] opacity-60" />
      </div>

      {/* Animated Top Border */}
      <div className="absolute top-0 left-0 right-0 h-[1px] bg-gradient-to-r from-transparent via-blue-500/50 to-transparent" />

      {/* ─────────────── TOP ROW: Brand + Tickers + Right Actions ─────────────── */}
      <div className="relative border-b border-white/5">
        <div className="mx-auto max-w-[1920px] px-4 md:px-6">
          <div className="flex h-14 items-center justify-between gap-3 md:h-20">

            {/* Modern Brand Section */}
            <div className="flex shrink-0 items-center gap-4 md:min-w-[240px]">
              <Link href="/" className="group flex items-center gap-3 relative">
                <div className="relative w-10 h-10 flex items-center justify-center rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-600 shadow-[0_0_15px_rgba(37,99,235,0.4)] group-hover:shadow-[0_0_25px_rgba(37,99,235,0.6)] transition-all duration-300 transform group-hover:scale-105">
                  <ForexsAILogoIcon className="text-white" size={22} />
                  <div className="absolute inset-0 rounded-xl bg-white/20 opacity-0 group-hover:opacity-100 transition-opacity" />
                </div>
                <div className="flex flex-col justify-center">
                  <h1 className="text-xl font-black tracking-tight text-white leading-none font-sans">
                    FOREXS<span className="text-blue-500">AI</span>
                  </h1>
                  <p className="text-[10px] font-bold text-slate-400 tracking-[0.2em] uppercase leading-none mt-1 group-hover:text-blue-400 transition-colors">
                    Intelligence
                  </p>
                </div>
              </Link>
            </div>

            {/* Center Content (Injected Tickers) */}
            <div className="hidden min-w-0 flex-1 justify-center px-4 md:flex">
              {centerContent}
            </div>

            {/* Right Actions */}
            <div className="flex min-w-0 items-center justify-end gap-2 md:min-w-[240px] md:gap-4">
              {rightContent}
              <LanguageSwitcher />
            </div>
          </div>
        </div>
      </div>

      {/* ─────────────── BOTTOM ROW: Nav + CTA ─────────────── */}
      <div className="relative bg-white/[0.01]">
        <div className="mx-auto max-w-[1920px] px-2 md:px-6">
          <div className="flex h-12 items-center justify-between gap-2">

            {/* Modern Tabs */}
            <div className="flex min-w-0 items-center gap-1 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
              {navItems.map((item) => {
                const isActive = item.key === activePage;
                const Icon = item.icon;
                return (
                  <Link
                    key={item.key}
                    href={item.href}
                    className={`relative flex shrink-0 items-center gap-2 whitespace-nowrap px-3 py-1.5 md:px-4 rounded-lg text-sm font-medium transition-all duration-300 group overflow-hidden ${isActive
                      ? "text-white bg-white/10 shadow-[0_0_10px_rgba(255,255,255,0.05)]"
                      : "text-slate-400 hover:text-white hover:bg-white/5"
                      }`}
                  >
                    <Icon className={`w-4 h-4 ${isActive ? item.iconColor : "text-slate-500 group-hover:text-slate-300"}`} />
                    <span>{item.label}</span>
                    {isActive && (
                      <div className="absolute bottom-0 left-0 w-full h-[2px] bg-gradient-to-r from-transparent via-blue-500 to-transparent" />
                    )}
                  </Link>
                );
              })}
            </div>

            {/* Bottom Right CTA */}
            <div>
              {bottomRightContent}
            </div>

          </div>
        </div>
      </div>
    </header>
  );
}
