"use client";

import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { SPRING } from "@/lib/feedback/tokens";

/** Açılır menünün ortak davranışı: dışarı tıklayınca ve Escape ile kapanır, odak düğmeye döner. */
export function Menu({ trigger, triggerClassName, label, align = "left", panelClassName = "w-72", children }: {
  trigger: (open: boolean) => ReactNode;
  triggerClassName: string;
  label?: string;
  align?: "left" | "right";
  panelClassName?: string;
  children: (close: () => void) => ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const id = useId();
  const close = useCallback(() => setOpen(false), []);

  useEffect(() => {
    if (!open) return;
    const onPointer = (e: PointerEvent) => {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div
      ref={root}
      className="relative"
      onBlur={(e) => {
        if (e.relatedTarget && !root.current?.contains(e.relatedTarget as Node)) setOpen(false);
      }}
    >
      <button ref={button} type="button" aria-expanded={open} aria-controls={open ? id : undefined} aria-label={label} onClick={() => setOpen((v) => !v)} className={triggerClassName}>
        {trigger(open)}
      </button>
      <AnimatePresence>
        {open && (
          <motion.div
            id={id}
            initial={{ opacity: 0, y: -6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={SPRING.snappy}
            className={`absolute top-full z-50 mt-2 max-h-[calc(100dvh-88px)] max-w-[calc(100vw-24px)] overflow-y-auto rounded-3xl border border-line/10 bg-overlay p-2 text-ink shadow-elev-3 ${align === "right" ? "right-0" : "left-0"} ${panelClassName}`}
          >
            {children(close)}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function MenuLink({ href, icon, title, note, active, onClick }: {
  href: string; icon?: ReactNode; title: string; note?: ReactNode; active?: boolean; onClick?: () => void;
}) {
  return (
    <Link
      href={href}
      onClick={onClick}
      aria-current={active ? "page" : undefined}
      className={`flex min-h-[48px] items-center gap-3 rounded-2xl px-3 py-2 transition-colors hover:bg-ink/[0.07] ${active ? "bg-ink/[0.09]" : ""}`}
    >
      {icon && <span className="shrink-0 text-ink-2" aria-hidden>{icon}</span>}
      <span className="min-w-0 flex-1">
        <span className="block text-[15px] font-semibold">{title}</span>
        {note && <span className="block text-[13px] leading-snug text-ink-2">{note}</span>}
      </span>
    </Link>
  );
}
