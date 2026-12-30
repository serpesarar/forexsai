"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { SPRING } from "@/lib/feedback/tokens";
import { useI18n } from "@/lib/i18n";
import { SAI_LINES } from "./saiLines";

const SHOW_MS = 4200;
const WIDTH = 248;
const EDGE = 12;

interface Bubble { text: string; left: number; tail: number; top?: number; bottom?: number }

/** Sai'nin konuşma balonu. Sayfanın üstüne çizilir ki dar kutularda kesilmesin; kaydırınca kapanır. */
export function useSaiBubble() {
  const { locale } = useI18n();
  const [bubble, setBubble] = useState<Bubble | null>(null);
  const turn = useRef(-1);
  const close = useCallback(() => setBubble(null), []);

  const speak = useCallback((el: HTMLElement) => {
    const lines = SAI_LINES[locale === "tr" ? "tr" : "en"];
    // İlk söz rastgele, sonrakiler sırayla: arka arkaya aynı söz gelmez
    turn.current = turn.current < 0 ? Math.floor(Math.random() * lines.length) : (turn.current + 1) % lines.length;
    const box = el.getBoundingClientRect();
    const center = box.left + box.width / 2;
    const left = Math.max(EDGE, Math.min(window.innerWidth - WIDTH - EDGE, center - WIDTH / 2));
    const place = box.top > 120 ? { bottom: window.innerHeight - box.top + 8 } : { top: box.bottom + 8 };
    setBubble({ text: lines[turn.current], left, tail: Math.max(18, Math.min(WIDTH - 18, center - left)), ...place });
  }, [locale]);

  useEffect(() => {
    if (!bubble) return;
    const timer = window.setTimeout(close, SHOW_MS);
    window.addEventListener("scroll", close, { passive: true, capture: true });
    window.addEventListener("resize", close);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("scroll", close, { capture: true });
      window.removeEventListener("resize", close);
    };
  }, [bubble, close]);

  const node = typeof document === "undefined" ? null : createPortal(
    <AnimatePresence>
      {bubble && (
        <motion.p
          key={bubble.text}
          role="status"
          initial={{ opacity: 0, scale: 0.85, y: bubble.top === undefined ? 8 : -8 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, transition: { duration: 0.12 } }}
          transition={SPRING.playful}
          style={{ left: bubble.left, top: bubble.top, bottom: bubble.bottom, width: WIDTH, transformOrigin: `${bubble.tail}px ${bubble.top === undefined ? "100%" : "0%"}` }}
          className="pointer-events-none fixed z-[200] m-0 rounded-2xl bg-ink px-4 py-3 text-center text-[15px] font-medium leading-snug text-canvas shadow-2xl"
        >
          <span aria-hidden className={`absolute h-3 w-3 -translate-x-1/2 rotate-45 bg-ink ${bubble.top === undefined ? "-bottom-1.5" : "-top-1.5"}`} style={{ left: bubble.tail }} />
          <span className="relative">{bubble.text}</span>
        </motion.p>
      )}
    </AnimatePresence>,
    document.body,
  );
  return { speak, node };
}
