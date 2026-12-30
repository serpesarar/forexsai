"use client";

import { X } from "lucide-react";
import { motion } from "framer-motion";
import { useEffect, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useDialogFocus } from "@/components/ui/useDialogFocus";
import { DURATION, SPRING } from "@/lib/feedback/tokens";

/** Ortak pencere: Esc ve dışına dokunma kapatır, odak içeride kalır. AnimatePresence içinde kullanılır. */
export function Sheet({ title, badge, onClose, children, footer, wide = false }: {
  title: ReactNode; badge?: ReactNode; onClose: () => void; children: ReactNode; footer?: ReactNode; wide?: boolean;
}) {
  const panel = useRef<HTMLDivElement>(null);
  const heading = useRef(`sheet-${Math.random().toString(36).slice(2)}`);
  useDialogFocus(true, panel);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return createPortal(
    <motion.div
      initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: DURATION.quick }}
      className="fixed inset-0 z-[90] flex items-end justify-center bg-[#1B131D]/75 p-3 sm:items-center sm:p-6"
      onClick={onClose}
    >
      <motion.div
        ref={panel} tabIndex={-1} role="dialog" aria-modal="true" aria-labelledby={heading.current}
        initial={{ y: 20, scale: 0.97 }} animate={{ y: 0, scale: 1 }} exit={{ y: 10, scale: 0.98 }} transition={SPRING.snappy}
        onClick={(e) => e.stopPropagation()}
        className={`flex max-h-[88vh] w-full flex-col overflow-hidden rounded-3xl bg-panel text-ink shadow-elev-3 outline-none ${wide ? "max-w-3xl" : "max-w-2xl"}`}
      >
        <div className="flex items-center gap-3 px-5 py-4 md:px-6">
          <h2 id={heading.current} className="flex min-w-0 flex-1 items-center gap-2 font-display !text-xl font-bold">{title}</h2>
          {badge}
          <button type="button" onClick={onClose} aria-label="Kapat" className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-ink-2 hover:bg-raised hover:text-ink">
            <X size={20} aria-hidden />
          </button>
        </div>
        {children}
        {footer}
      </motion.div>
    </motion.div>,
    document.body,
  );
}
