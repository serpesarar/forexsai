"use client";

/**
 * Sai: ForexSAI'nin maskotu, küçük bir gergedan (犀, Japonca "sai"). Boynuzu bir mum çubuğudur;
 * kulağı gövdeden sonra, daha gevşek yayla hareket eder.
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
const GAZE_MAX = 1.8;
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
const EAR: Record<MascotMood, number | number[]> = {
  idle: 0, curious: -12, happy: [0, 8, -20, 14, 0], worried: 22, sleepy: 26,
};
const HORN: Record<MascotMood, number> = { idle: 1, curious: 1, happy: 1, worried: 0.7, sleepy: 0.4 };
const MOUTH: Record<MascotMood, string> = {
  idle: "M57 54 Q63 58 69 54.5",
  curious: "M60 55.5 Q63 57 66 55.5",
  happy: "M55.5 53 Q63 62 70 53.5",
  worried: "M57 57 Q63 53 69 57",
  sleepy: "M60 55.5 Q63 56.3 66 55.5",
};
/** Çizim alanı enine; yükseklik oranı buradan gelir */
const VIEW = { x: 0, y: 3, w: 88, h: 76 };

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
        <motion.g style={{ originX: "50%", originY: "50%" }} initial={false} animate={{ scaleY: lids }} transition={{ duration: 0.08 }}>
          <ellipse cx={52} cy={40} rx={3.2} ry={4.3} fill={INK} />
          <circle cx={53.2} cy={38.4} r={1} fill="#fff" />
        </motion.g>
      </motion.g>
      <ellipse cx={73} cy={48} rx={1.3} ry={1.8} fill="rgb(var(--fx-ink-3))" />
      <path d={MOUTH[mood]} fill="none" stroke={INK} strokeWidth={2.2} strokeLinecap="round" />
    </>
  );
}

function Figure({ mood, still, gaze }: { mood: MascotMood; still: boolean; gaze: ReturnType<typeof useGaze> }) {
  const blink = useBlink(!still && mood !== "sleepy");
  const airborne = mood === "happy" && !still;
  const id = useId();
  const skin = `url(#${id}skin)`;
  return (
    <svg viewBox={`${VIEW.x} ${VIEW.y} ${VIEW.w} ${VIEW.h}`} className="h-full w-full overflow-visible" aria-hidden>
      <defs>
        <linearGradient id={`${id}skin`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0.45" stopColor="#f4f7ff" />
          <stop offset="1" stopColor="#b4bfd8" />
        </linearGradient>
        <linearGradient id={`${id}horn`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#67e8f9" />
          <stop offset="1" stopColor="#0fb5d3" />
        </linearGradient>
      </defs>
      <motion.ellipse cx={34} cy={76} rx={29} ry={2.4} fill="#000" opacity={0.35} initial={false} animate={{ scaleX: airborne ? [1, 1.08, 0.7, 1.05, 1] : 1 }} transition={bodyTransition(mood)} />
      <motion.g style={{ originX: "50%", originY: "100%" }} initial={false} animate={still ? BODY.idle : BODY[mood]} transition={bodyTransition(mood)}>
        <path d="M7 51 Q2 53 4 60" fill="none" stroke="#b4bfd8" strokeWidth={3} strokeLinecap="round" />
        <rect x={15} y={58} width={11} height={17} rx={5} fill="#7e8aa8" />
        <rect x={36} y={58} width={11} height={17} rx={5} fill="#7e8aa8" />
        <path d="M6 54 C6 41 16 35 30 36 L48 40 L50 60 C48 67 40 69 30 69 L17 69 C10 69 6 63 6 54Z" fill="#cdd6ea" />
        <rect x={9} y={60} width={12} height={16} rx={5.5} fill="#cdd6ea" />
        <rect x={30} y={60} width={12} height={16} rx={5.5} fill="#cdd6ea" />
        <motion.g style={{ originX: "70%", originY: "100%" }} initial={false} animate={{ rotate: still ? 0 : EAR[mood] }} transition={mood === "happy" ? { duration: 0.74, ease: EASE.standard } : { ...SPRING.playful, damping: 12 }}>
          <path d="M31 29 Q24 14 31 11 Q40 13 41 27Z" fill="#dfe5f4" />
          <path d="M33 23 Q29.5 16 32 14.5 Q36.5 17 37 23Z" fill="#8b97b5" />
        </motion.g>
        <path d="M54 27 Q55 19 60 15 Q64 22 63 33Z" fill="#22b8d3" />
        <path d="M26 40 C26 27 36 20 47 21 C57 22 62 29 66 36 C74 38 79 44 78 52 C77 60 70 64 60 63 C54 66 46 67 39 63 C30 59 26 50 26 40Z" fill={skin} />
        <g transform="rotate(16 71 40)">
          <motion.g initial={false} animate={{ opacity: HORN[mood] }} transition={{ duration: 0.3 }}>
            <path d="M71 8V40" stroke="#22d3ee" strokeWidth={2.6} strokeLinecap="round" />
            <rect x={65.5} y={16} width={11} height={25} rx={3.5} fill={`url(#${id}horn)`} />
          </motion.g>
        </g>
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
    <span ref={gaze.ref} className="block" style={{ width: size * 1.06, height: (size * 1.06 * VIEW.h) / VIEW.w }} data-mascot-mood={mood}>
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
