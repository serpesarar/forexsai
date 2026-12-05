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
    <nav className="sticky top-0 z-50 border-b border-white/[0.065] bg-[#111113]/92 backdrop-blur-xl">
      <div className="mx-auto flex max-w-[1680px] items-center gap-3 px-3.5 py-2 md:px-6">
        {/* Brand */}
        <Link href="/" className="flex shrink-0 items-center gap-2 group">
          <span className="flex h-7 w-7 items-center justify-center rounded-[8px] border border-white/[0.08] bg-[#1A1A1E] text-[#4F8CFF] transition-colors group-hover:border-[#4F8CFF]/40">
            <BrainCircuit size={15} />
          </span>
          <span className="hidden sm:inline-flex items-baseline gap-0.5">
            <span className="text-[13px] font-semibold tracking-[0.12em] text-[#E6EDF3]">
              FOREXS
            </span>
            <span className="text-[13px] font-normal tracking-[0.12em] text-[#4F8CFF]">AI</span>
          </span>
        </Link>

        {/* Home Dual-Scene macOS Segmented Switch (Canlı Grafik ↔ Komuta Merkezi) */}
        {hasSceneSwitch && onViewModeChange && (
          <div
            role="tablist"
            aria-label={L("Ana ekran görünümü", "Home screen view")}
            className="flex shrink-0 items-center gap-0.5 rounded-[10px] border border-white/[0.07] bg-[#1A1A1E] p-[3px]"
          >
            {(
              [
                {
                  id: "chart" as HomeViewMode,
                  label: L("Canlı Grafik", "Live Chart"),
                  icon: <CandlestickChart size={13} />,
                },
                {
                  id: "command" as HomeViewMode,
                  label: L("Komuta Merkezi", "Command Center"),
                  icon: <LayoutGrid size={13} />,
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
                  className={`relative flex items-center gap-1.5 rounded-[7px] px-2.5 py-1.5 text-[11.5px] font-medium transition-colors cursor-pointer ${
                    active ? "text-[#F2F2F5]" : "text-[#9AA4B2] hover:text-[#E6EDF3]"
                  }`}
                >
                  {active && (
                    <motion.span
                      layoutId="home-scene-pill"
                      transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
                      className="absolute inset-0 rounded-[7px] bg-[#28282E] border border-[#4F8CFF]/35 shadow-[0_1px_2px_rgba(0,0,0,0.45)]"
                      aria-hidden
                    />
                  )}
                  <span className="relative z-10 flex items-center gap-1.5">
                    <span className={active ? "text-[#4F8CFF]" : "opacity-75"}>{opt.icon}</span>
                    <span>{opt.label}</span>
                  </span>
                </button>
              );
            })}
            <span className="hidden lg:inline-flex items-center justify-center rounded-[5px] border border-white/[0.07] bg-white/[0.03] px-1.5 py-0.5 ml-1 mr-0.5 font-mono text-[9.5px] text-[#6B7280]">
              G
            </span>
          </div>
        )}

        {/* Navigation Tabs */}
        <div className="flex flex-1 items-center gap-1 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
          {tabs.map((t) => {
            const active = t.match(pathname);
            return (
              <Link
                key={t.href}
                href={t.href}
                className={`relative shrink-0 rounded-[8px] px-3 py-1.5 font-mono text-[10px] font-medium tracking-[0.16em] transition-all duration-150 ${
                  active
                    ? "border border-[#4F8CFF]/35 bg-[#4F8CFF]/12 text-[#E6EDF3]"
                    : "border border-transparent text-[#9AA4B2] hover:text-[#E6EDF3] hover:bg-white/[0.04]"
                }`}
              >
                {t.label}
                {active && (
                  <motion.span
                    layoutId="neural-nav-glow"
                    className="pointer-events-none absolute inset-0 rounded-[8px]"
                    aria-hidden
                  />
                )}
              </Link>
            );
          })}
        </div>

        {/* Right Cluster */}
        <div className="flex shrink-0 items-center gap-2">
          <LangToggle />
          <UserMenu />
        </div>
      </div>
    </nav>
  );
}
