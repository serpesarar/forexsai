"use client";

/**
 * Fitil: ForexSAI'nin maskotu. Hem mum hem mum grafiği; tepesindeki kor fitil ikincil hareketi taşır.
 * Rengi bilerek nötrdür (yeşil/kırmızı değil) ve yalnız arayüz olaylarına tepki verir, piyasaya değil.
 */
import { motion, useMotionValue, useReducedMotionConfig, useSpring, type Transition } from "framer-motion";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { feedback } from "@/lib/feedback";
import { useFeedbackPreferences } from "@/lib/feedback/preferences";
import { EASE, SPRING, type FeedbackSpec, type MascotMood } from "@/lib/feedback/tokens";

const REACTION_MS = 1500;
const BLINK_MS = 130;
const BLINK_GAP_MS: [number, number] = [2600, 6200];
/** Göz bebeğinin en fazla kayması (SVG birimi) ve tam kaymaya ulaştığı uzaklık (px) */
const GAZE_MAX = 2.2;
const GAZE_RANGE_PX = 260;

type Pose = Record<"y" | "scaleX" | "scaleY" | "rotate", number | number[]>;

/** happy: hazırlık (çömelme) → esneme (sıçrama) → ezilme (iniş) → oturma */
const BODY: Record<MascotMood, Pose> = {
  idle: { y: 0, scaleX: 1, scaleY: 1, rotate: 0 },
  curious: { y: -1, scaleX: 0.98, scaleY: 1.04, rotate: 6 },
  happy: { y: [0, 2, -11, 0, 0], scaleX: [1, 1.1, 0.92, 1.07, 1], scaleY: [1, 0.86, 1.12, 0.92, 1], rotate: 0 },
  worried: { y: 1, scaleX: 1.03, scaleY: 0.94, rotate: [0, -3, 3, -2, 0] },
  sleepy: { y: 2, scaleX: 1.03, scaleY: 0.95, rotate: 3 },
};
const WICK: Record<MascotMood, number | number[]> = {
  idle: 0, curious: -12, happy: [0, 8, -20, 14, 0], worried: 22, sleepy: 26,
};
const EMBER: Record<MascotMood, number> = { idle: 0.9, curious: 1, happy: 1, worried: 0.55, sleepy: 0.25 };
const MOUTH: Record<MascotMood, string> = {
  idle: "M28 49 Q32 51.5 36 49",
  curious: "M30.5 50 Q32 51 33.5 50",
  happy: "M26.5 48 Q32 55 37.5 48",
  worried: "M28 51.5 Q32 48.5 36 51.5",
  sleepy: "M30 50 Q32 50.6 34 50",
};

const isSequence = (mood: MascotMood) => mood === "happy" || mood === "worried";
const bodyTransition = (mood: MascotMood): Transition =>
  isSequence(mood) ? { duration: 0.62, ease: EASE.standard, times: mood === "happy" ? [0, 0.2, 0.48, 0.74, 1] : undefined } : SPRING.playful;

/** Kalıcı ruh hâli; motor olay yayınladığında kısa süre tepki gösterip geri döner. */
function useMascotMood(base: MascotMood) {
  const [reaction, setReaction] = useState<MascotMood | null>(null);
  const timer = useRef<number>();
  const react = useCallback((mood: MascotMood, delay = 0) => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      setReaction(mood);
      timer.current = window.setTimeout(() => setReaction(null), REACTION_MS);
    }, delay);
  }, []);
  useEffect(() => {
    const off = feedback.subscribe((_, spec: FeedbackSpec) => {
      if (spec.mascot) react(spec.mascot.mood, spec.mascot.at);
    });
    return () => {
      off();
      window.clearTimeout(timer.current);
    };
  }, [react]);
  return { mood: reaction ?? base, react };
}

function useBlink(active: boolean) {
  const [closed, setClosed] = useState(false);
  useEffect(() => {
    if (!active) return;
    let timer: number;
    const next = () => {
      timer = window.setTimeout(() => {
        setClosed(true);
        timer = window.setTimeout(() => {
          setClosed(false);
          next();
        }, BLINK_MS);
      }, BLINK_GAP_MS[0] + Math.random() * (BLINK_GAP_MS[1] - BLINK_GAP_MS[0]));
    };
    next();
    return () => window.clearTimeout(timer);
  }, [active]);
  return active && closed;
}

/** Gözler imleci izler. Dokunmatikte imleç olmadığı için devreye girmez. */
function useGaze(active: boolean) {
  const ref = useRef<HTMLSpanElement>(null);
  const x = useSpring(useMotionValue(0), SPRING.gentle);
  const y = useSpring(useMotionValue(0), SPRING.gentle);
  useEffect(() => {
    if (!active || !window.matchMedia?.("(pointer: fine)").matches) return;
    const onMove = (e: PointerEvent) => {
      const box = ref.current?.getBoundingClientRect();
      if (!box) return;
      const clamp = (v: number) => Math.max(-1, Math.min(1, v / GAZE_RANGE_PX)) * GAZE_MAX;
      x.set(clamp(e.clientX - box.left - box.width / 2));
      y.set(clamp(e.clientY - box.top - box.height / 2));
    };
    window.addEventListener("pointermove", onMove, { passive: true });
    return () => window.removeEventListener("pointermove", onMove);
  }, [active, x, y]);
  return { ref, x, y };
}

const INK = "rgb(var(--fx-canvas))";

function Face({ mood, blink, gaze }: { mood: MascotMood; blink: boolean; gaze: ReturnType<typeof useGaze> }) {
  const lids = mood === "sleepy" || blink ? 0.12 : mood === "curious" ? 1.15 : 1;
  return (
    <>
      <motion.g style={{ x: gaze.x, y: gaze.y }}>
        {[26, 38].map((cx) => (
          <motion.ellipse key={cx} cx={cx} cy={41} rx={2.5} ry={3.4} fill={INK} style={{ originX: "50%", originY: "50%" }} initial={false} animate={{ scaleY: lids }} transition={{ duration: 0.08 }} />
        ))}
      </motion.g>
      <path d={MOUTH[mood]} fill="none" stroke={INK} strokeWidth={1.8} strokeLinecap="round" />
    </>
  );
}

function Figure({ mood, still, gaze }: { mood: MascotMood; still: boolean; gaze: ReturnType<typeof useGaze> }) {
  const blink = useBlink(!still && mood !== "sleepy");
  const airborne = mood === "happy" && !still;
  const wax = useId();
  return (
    <svg viewBox="0 0 64 80" className="h-full w-full overflow-visible" aria-hidden>
      <motion.ellipse cx={32} cy={73} rx={15} ry={2.6} fill="#000" opacity={0.35} initial={false} animate={{ scaleX: airborne ? [1, 1.08, 0.7, 1.05, 1] : 1 }} transition={bodyTransition(mood)} />
      <motion.g style={{ originX: "50%", originY: "100%" }} initial={false} animate={still ? BODY.idle : BODY[mood]} transition={bodyTransition(mood)}>
        {/* Fitil gövdeden sonra, daha gevşek yayla hareket eder (follow-through) */}
        <motion.g style={{ originX: "50%", originY: "100%" }} initial={false} animate={{ rotate: still ? 0 : WICK[mood] }} transition={mood === "happy" ? { duration: 0.74, ease: EASE.standard } : { ...SPRING.playful, damping: 12 }}>
          <path d="M32 24 Q32.5 17 32 11" stroke="rgb(var(--fx-ink-3))" strokeWidth={2.4} strokeLinecap="round" fill="none" />
          <motion.circle cx={32} cy={9} r={3.6} fill="rgb(var(--fx-brand))" initial={false} animate={{ opacity: EMBER[mood] }} transition={{ duration: 0.3 }} />
        </motion.g>
        <linearGradient id={wax} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0.45" stopColor="rgb(var(--fx-ink))" />
          <stop offset="1" stopColor="rgb(var(--fx-ink-2))" />
        </linearGradient>
        <rect x={16} y={23} width={32} height={49} rx={11} fill={`url(#${wax})`} />
        <Face mood={mood} blink={blink} gaze={gaze} />
      </motion.g>
    </svg>
  );
}

/** label verilirse dokunulabilir düğme olur; verilmezse süstür ve ekran okuyucudan gizlenir. */
export function Mascot({ mood: base = "idle", size = 72, label, className = "" }: {
  mood?: MascotMood; size?: number; label?: string; className?: string;
}) {
  const enabled = useFeedbackPreferences((s) => s.mascotEnabled);
  const still = useReducedMotionConfig() ?? false;
  const { mood, react } = useMascotMood(base);
  const gaze = useGaze(enabled && !still);
  if (!enabled) return null;

  const figure = (
    <span ref={gaze.ref} className="block" style={{ width: size * 0.8, height: size }} data-mascot-mood={mood}>
      <Figure mood={mood} still={still} gaze={gaze} />
    </span>
  );
  if (!label) return <span className={`inline-block ${className}`} aria-hidden>{figure}</span>;
  return (
    <button type="button" aria-label={label} data-feedback="select" onClick={() => react("happy")} className={`inline-block rounded-2xl ${className}`}>
      {figure}
    </button>
  );
}
