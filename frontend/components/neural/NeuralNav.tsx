"use client";

/**
 * NeuralNav — Unified Space Black Matte command navigation bar across ForexSAI.
 * Supports optional home scene switcher (`Canlı Grafik` ↔ `Komuta Merkezi`)
 * when rendered on `/` so the entire portal feels like one cohesive institutional OS.
 */

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion } from "framer-motion";
import { BrainCircuit, CandlestickChart, LayoutGrid } from "lucide-react";
import { LangToggle, useNeuralLocale } from "./i18n";
import { useIsOwner } from "./OwnerGuard";
import UserMenu from "@/components/UserMenu";
import { SoundToggle } from "@/components/feedback/SoundToggle";
import { SPRING } from "@/lib/feedback/tokens";

export type HomeViewMode = "chart" | "command";

export interface NeuralNavProps {
  viewMode?: HomeViewMode;
  onViewModeChange?: (mode: HomeViewMode) => void;
}

export default function NeuralNav({ viewMode, onViewModeChange }: NeuralNavProps = {}) {
  const { L } = useNeuralLocale();
  const pathname = usePathname() ?? "/";
  const isOwner = useIsOwner();
  const hasSceneSwitch = Boolean(viewMode && onViewModeChange);

  const tabs = [
    { href: "/", label: L("PANEL", "PANEL"), match: (p: string) => p === "/" },
    { href: "/neural/ndx", label: "NASDAQ", match: (p: string) => p.startsWith("/neural/ndx") },
    { href: "/neural/dax", label: "DAX", match: (p: string) => p.startsWith("/neural/dax") },
    { href: "/neural/xauusd", label: L("ALTIN", "GOLD"), match: (p: string) => p.startsWith("/neural/xauusd") },
    { href: "/neural/usoil", label: L("PETROL", "OIL"), match: (p: string) => p.startsWith("/neural/usoil") },
    { href: "/oil", label: L("GEMİ HARİTASI", "SHIP MAP"), match: (p: string) => p.startsWith("/oil") },
    { href: "/news-correlation", label: L("HABER", "NEWS"), match: (p: string) => p.startsWith("/news-correlation") },
    ...(isOwner
      ? [{ href: "/evolution", label: L("EVRİM", "EVOLUTION"), match: (p: string) => p.startsWith("/evolution") }]
      : []),
  ];

  return (
    <nav className="sticky top-0 z-50 border-b border-white/[0.08] bg-canvas/[0.94] backdrop-blur-2xl">
      <div className="mx-auto flex h-10 md:h-11 max-w-[1680px] items-center justify-between md:justify-start gap-2 sm:gap-3 px-2.5 md:px-6">
        {/* 2026 Liquid Glass Brand */}
        <Link href="/" className="flex shrink-0 items-center gap-1.5 group">
          <span className="flex h-6 w-6 items-center justify-center rounded-[7px] border border-[#F0B44C]/30 bg-gradient-to-b from-[#F0B44C]/20 to-[#F0B44C]/05 text-[#F0B44C] shadow-[inset_0_1px_0_rgba(255,255,255,0.18)] transition-all group-hover:border-[#F0B44C]/55">
            <BrainCircuit size={13} />
          </span>
          <span className="hidden sm:inline-flex items-baseline gap-0.5">
            <span className="text-[12px] font-semibold tracking-[0.14em] text-ink">
              FOREXS
            </span>
            <span className="text-[12px] font-medium tracking-[0.14em] text-[#F0B44C]">AI</span>
          </span>
        </Link>

        {/* Home Dual-Scene 2026 Tactile Satin Segmented Control (Grafik | Komuta) */}
        {hasSceneSwitch && onViewModeChange && (
          <div
            role="tablist"
            aria-label={L("Ana ekran görünümü", "Home screen view")}
            className="flex shrink-0 items-center gap-0.5 rounded-[8px] border border-white/[0.09] bg-panel p-[2px] shadow-[inset_0_1px_2px_rgba(0,0,0,0.45)]"
          >
            {(
              [
                {
                  id: "chart" as HomeViewMode,
                  label: L("Canlı Grafik", "Live Chart"),
                  shortLabel: L("Grafik", "Chart"),
                  icon: <CandlestickChart size={11.5} />,
                  activeAccent: "text-[#2ED49A]",
                },
                {
                  id: "command" as HomeViewMode,
                  label: L("Komuta Merkezi", "Command Center"),
                  shortLabel: L("Komuta", "Command"),
                  icon: <LayoutGrid size={11.5} />,
                  activeAccent: "text-[#F0B44C]",
                },
              ] as const
            ).map((opt) => {
              const active = viewMode === opt.id;
              return (
                <button
                  key={opt.id}
                  role="tab"
                  aria-selected={active}
                  onClick={() => onViewModeChange(opt.id)}
                  title={L("Görünüm değiştir (Kısayol: G)", "Switch view (Shortcut: G)")}
                  className={`relative flex !min-h-0 h-6 items-center gap-1 rounded-[6px] px-2.5 text-[10.5px] sm:text-[11px] font-semibold transition-colors cursor-pointer whitespace-nowrap ${
                    active ? "text-white" : "text-ink-2 hover:text-ink"
                  }`}
                >
                  {active && (
                    <motion.span
                      layoutId="home-scene-pill"
                      transition={SPRING.snappy}
                      className="absolute inset-0 rounded-[6px] border border-white/[0.18] bg-gradient-to-b from-[#2D3240] to-[#1E222D] shadow-[inset_0_1px_0_rgba(255,255,255,0.22),0_2px_8px_rgba(0,0,0,0.4)]"
                      aria-hidden
                    />
                  )}
                  <span className="relative z-10 flex items-center gap-1">
                    <span className={active ? opt.activeAccent : "opacity-75"}>{opt.icon}</span>
                    <span className="sm:hidden">{opt.shortLabel}</span>
                    <span className="hidden sm:inline">{opt.label}</span>
                  </span>
                </button>
              );
            })}
            <span className="hidden lg:inline-flex items-center justify-center rounded-[4px] border border-white/[0.08] bg-black/40 px-1 py-0.5 ml-1 mr-0.5 font-mono text-[9px] text-ink-2">
              G
            </span>
          </div>
        )}

        {/* Phones: switch instrument in place on neural pages (the bottom bar only opens NASDAQ) */}
        {!hasSceneSwitch && pathname.startsWith("/neural/") && (
          <div className="flex min-w-0 flex-1 items-center justify-center gap-0.5 md:hidden">
            {tabs.slice(1, 5).map((t) => {
              const active = t.match(pathname);
              return (
                <Link
                  key={t.href}
                  href={t.href}
                  aria-current={active ? "page" : undefined}
                  className={`flex h-8 items-center rounded-[8px] px-2.5 text-[12px] font-semibold transition-colors ${
                    active ? "bg-raised text-ink" : "text-ink-3"
                  }`}
                >
                  {t.label}
                </Link>
              );
            })}
          </div>
        )}

        {/* Navigation Tabs (Desktop only — Mobile uses Institutional Bottom Tab Bar) */}
        <div className="hidden md:flex flex-1 items-center gap-1 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
          {tabs.map((t) => {
            const active = t.match(pathname);
            return (
              <Link
                key={t.href}
                href={t.href}
                className={`relative shrink-0 rounded-[7px] px-2.5 py-1 font-mono text-[10px] font-medium tracking-[0.12em] transition-all duration-150 ${
                  active
                    ? "border border-white/[0.18] bg-gradient-to-b from-[#2C313E] to-[#1E222D] text-white font-semibold shadow-[inset_0_1px_0_rgba(255,255,255,0.2)]"
                    : "text-ink-2 hover:text-ink hover:bg-raised"
                }`}
              >
                {t.label}
                {active && (
                  <motion.span
                    layoutId="neural-nav-glow"
                    className="pointer-events-none absolute inset-0 rounded-[7px]"
                    aria-hidden
                  />
                )}
              </Link>
            );
          })}
        </div>

        {/* Right Cluster */}
        <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
          <SoundToggle />
          <LangToggle />
          <div className="hidden md:block">
            <UserMenu />
          </div>
        </div>
      </div>
    </nav>
  );
}
