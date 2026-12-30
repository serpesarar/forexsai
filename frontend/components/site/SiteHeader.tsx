"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, X } from "lucide-react";
import { LanguageSwitcher } from "@/components/LanguageSwitcher";
import { useSiteCopy } from "@/lib/site";
import { ButtonLink } from "./Button";
import { Logo } from "@/components/layout/Logo";

export function SiteHeader({ floating = false }: { floating?: boolean }) {
  const { nav } = useSiteCopy();
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    if (!floating) return;
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [floating]);
  const clear = floating && !scrolled && !open;
  const links = [
    { href: "/features", label: nav.features },
    { href: "/demo", label: nav.demo },
    { href: "/pricing", label: nav.pricing },
    { href: "/about", label: nav.about },
  ];

  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <header className={`sticky top-0 z-40 transition-colors duration-300 ${clear ? "bg-transparent" : floating ? "bg-canvas/85 backdrop-blur-lg" : "bg-canvas"}`}>
      <a href="#icerik" className="sr-only rounded-md bg-brand px-3 py-2 text-canvas focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:z-50">
        {nav.skip}
      </a>
      <div className="mx-auto flex h-[72px] max-w-6xl items-center gap-8 px-5 md:px-8">
        <Logo href="/welcome" />
        <nav aria-label={nav.menu} className="hidden items-center gap-1 lg:flex">
          {links.map(({ href, label }) => {
            const active = pathname?.replace(/\/$/, "") === href;
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                className={`flex h-11 items-center rounded-full px-4 text-[15px] font-medium transition-colors ${active ? "bg-raised text-ink" : "text-ink-2 hover:text-ink"}`}
              >
                {label}
              </Link>
            );
          })}
        </nav>
        <div className="ml-auto hidden items-center gap-3 lg:flex">
          <LanguageSwitcher />
          <ButtonLink href="/login" variant="ghost">{nav.login}</ButtonLink>
          <ButtonLink href="/signup">{nav.signup}</ButtonLink>
        </div>
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          aria-controls="site-menu"
          aria-label={open ? nav.closeMenu : nav.openMenu}
          className="-mr-2 ml-auto flex h-11 w-11 items-center justify-center rounded-lg text-ink-2 hover:bg-line/[0.06] hover:text-ink lg:hidden"
        >
          {open ? <X size={20} aria-hidden /> : <Menu size={20} aria-hidden />}
        </button>
      </div>
      {open && (
        <div id="site-menu" className="absolute inset-x-0 top-full border-b border-line/[0.08] bg-panel px-5 pb-6 pt-3 shadow-elev-3 lg:hidden">
          <nav aria-label={nav.menu} className="flex flex-col">
            {links.map(({ href, label }) => (
              <Link key={href} href={href} className="border-b border-line/[0.06] py-3.5 text-[16px] font-medium text-ink">
                {label}
              </Link>
            ))}
          </nav>
          <div className="mt-5 grid grid-cols-2 gap-3">
            <ButtonLink href="/login" variant="secondary">{nav.login}</ButtonLink>
            <ButtonLink href="/signup">{nav.signup}</ButtonLink>
          </div>
          <div className="mt-5 flex items-center justify-between text-[14px] text-ink-2">
            {nav.language}
            <LanguageSwitcher />
          </div>
        </div>
      )}
    </header>
  );
}
