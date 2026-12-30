"use client";

import type { ReactNode } from "react";
import { usePathname } from "next/navigation";
import landing from "@/components/welcome/landing.module.css";
import { SiteFooter } from "./SiteFooter";
import { SiteHeader } from "./SiteHeader";

/** Tanıtım sayfalarının çatısı. Ana sayfa gece görünümünü giyer ve başlık sahnenin üstünde yüzer. */
export function SiteShell({ children }: { children: ReactNode }) {
  const night = usePathname()?.replace(/\/$/, "") === "/welcome";
  return (
    <div className={`site-root flex min-h-[100dvh] flex-col bg-canvas text-ink ${night ? landing.night : ""}`}>
      <SiteHeader floating={night} />
      <main id="icerik" className="flex-1 p-0">{children}</main>
      <SiteFooter />
    </div>
  );
}
