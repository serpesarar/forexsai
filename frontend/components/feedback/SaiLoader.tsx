"use client";

/** Beklerken: Sai küçük bir mumu boynuzuyla havada tutar. Yazı hep yanındadır, hareket tek başına bilgi taşımaz. */
import { motion } from "framer-motion";
import { useEffect, useState } from "react";
import { useFeedbackPreferences } from "@/lib/feedback/preferences";
import { useCalmMotion } from "@/lib/useCalmMotion";
import { Mascot } from "./Mascot";

const LOOP = 1.9;

export function SaiLoader({ size = 72, className = "" }: { size?: number; className?: string }) {
  const enabled = useFeedbackPreferences((s) => s.mascotEnabled);
  const still = useCalmMotion();
  const [turn, setTurn] = useState(0);
  useEffect(() => {
    if (still || !enabled) return;
    const timer = window.setInterval(() => setTurn((n) => n + 1), (LOOP * 1000) / 2);
    return () => window.clearInterval(timer);
  }, [still, enabled]);
  if (!enabled) return null;
  if (still) return <Mascot size={size} className={className} />;

  const pushing = turn % 2 === 1;
  return (
    <span className={`relative inline-block ${className}`} style={{ paddingTop: size * 0.62 }} aria-hidden>
      <motion.span
        className="absolute rounded-[4px]"
        style={{ left: size * 0.71, top: size * 0.2, width: size * 0.13, height: size * 0.3 }}
        initial={false}
        animate={pushing
          ? { y: [size * 0.16, -size * 0.2], backgroundColor: ["#ff5c6e", "#22dda0"] }
          : { y: [-size * 0.2, size * 0.16], backgroundColor: ["#22dda0", "#ff5c6e"] }}
        transition={pushing ? { duration: 0.42, delay: 0.2, ease: [0.22, 1, 0.36, 1] } : { duration: LOOP / 2, ease: [0.5, 0, 0.9, 0.6] }}
      />
      <Mascot size={size} mood={pushing ? "push" : "idle"} />
    </span>
  );
}
