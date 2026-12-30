"use client";

/**
 * Sai: ForexSAI'nin maskotu, küçük bir gergedan (犀, Japonca "sai"). Boynuzu bir mum çubuğudur;
 * kulağı gövdeden sonra, daha gevşek yayla hareket eder. Üç boyutlu modelin parçaları üst üste biner, yüzü canlı çizilir.
 * Rengi bilerek nötrdür (yeşil/kırmızı değil) ve yalnız arayüz olaylarına, takvime ve modellerin uzlaşmasına tepki verir; fiyatın yönüne asla.
 */
import { motion, useMotionValue, useSpring, type Transition } from "framer-motion";
import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { feedback } from "@/lib/feedback";
import { useFeedbackPreferences } from "@/lib/feedback/preferences";
import { EASE, SPRING, type FeedbackSpec, type MascotMood } from "@/lib/feedback/tokens";
import { useCalmMotion } from "@/lib/useCalmMotion";
import { JOINT, SAI_EYE, SAI_INK, SAI_MOUTH, saiImage, type SaiPart } from "./saiShape";
import { SAI_SPRITES } from "./saiSprites";
import { useSaiBubble } from "./SaiBubble";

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
  push: { y: [0, 2, -9, -7, 0], scaleX: [1, 1.08, 0.95, 1, 1], scaleY: [1, 0.88, 1.08, 1, 1], rotate: 0 },
};
/** Kafa gövdeden ayrı döner: eksi yukarı. İtişte önce eğilir, sonra boynuzu savurur. */
const HEAD: Record<MascotMood, number | number[]> = {
  idle: 0, curious: -5, happy: [0, 7, -13, 4, 0], worried: 9, sleepy: 11, push: [0, 14, -22, -18, 0],
};
const EAR: Record<MascotMood, number | number[]> = {
  idle: 0, curious: -12, happy: [0, 8, -20, 14, 0], worried: 22, sleepy: 26, push: [0, 14, 20, 10, 0],
};
const GLOW: Record<MascotMood, number> = { idle: 0.35, curious: 0.8, happy: 0.9, worried: 0.15, sleepy: 0, push: 1 };
const MOUTH: Record<MascotMood, string> = {
  idle: SAI_MOUTH.rest,
  curious: "M61 58.8 Q65 60.8 69 58.4",
  happy: SAI_MOUTH.smile,
  worried: "M58 60.6 Q64 56.4 70.5 60",
  sleepy: "M61 59 Q65 60.2 69 58.8",
  push: SAI_MOUTH.smile,
};
/** Bundan küçükken nefes ve kuyruk hareketi seçilmez, boşuna çalışmasın */
const ALIVE_FROM = 52;
/** Bundan küçükken gömülü küçük resimler yeter; ayrı dosya inmez */
const DETAIL_FROM = 72;
/** Çizim alanı enine; yükseklik oranı buradan gelir */
const VIEW = { x: 0, y: 5, w: 84, h: 73 };

const isSequence = (mood: MascotMood) => mood === "happy" || mood === "worried" || mood === "push";
const bodyTransition = (mood: MascotMood): Transition =>
  isSequence(mood) ? { duration: 0.62, ease: EASE.standard, times: mood === "happy" || mood === "push" ? [0, 0.2, 0.48, 0.74, 1] : undefined } : SPRING.playful;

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

const FILL = "absolute inset-0";
const pct = (v: number, start: number, size: number) => `${((v - start) / size) * 100}%`;
/** Eklem noktası, çerçeveye oranla */
const pivot = ([x, y]: readonly [number, number]) => ({ originX: (x - VIEW.x) / VIEW.w, originY: (y - VIEW.y) / VIEW.h });
const origin = ([x, y]: readonly [number, number]) => ({ transformOrigin: `${pct(x, VIEW.x, VIEW.w)} ${pct(y, VIEW.y, VIEW.h)}` });

function Part({ part, sharp }: { part: SaiPart; sharp: boolean }) {
  const { box: [x, y, w, h], small } = SAI_SPRITES[part];
  return (
    <span
      className="absolute block bg-[length:100%_100%] bg-no-repeat"
      style={{
        left: pct(x, VIEW.x, VIEW.w), top: pct(y, VIEW.y, VIEW.h), width: pct(w, 0, VIEW.w), height: pct(h, 0, VIEW.h),
        // Büyük resim inene kadar altındaki küçük olan görünür
        backgroundImage: sharp ? `url(${saiImage(part)}), url(${small})` : `url(${small})`,
      }}
    />
  );
}

function Face({ mood, blink, gaze }: { mood: MascotMood; blink: boolean; gaze: ReturnType<typeof useGaze> }) {
  const lids = mood === "sleepy" || blink ? 0.1 : mood === "curious" ? 1.12 : 1;
  const id = useId();
  const { x, y, rx, ry } = SAI_EYE;
  return (
    <svg viewBox={`${VIEW.x} ${VIEW.y} ${VIEW.w} ${VIEW.h}`} className={`${FILL} h-full w-full overflow-visible`}>
      <radialGradient id={id} cx="0.5" cy="0.78" r="0.6">
        <stop offset="0" stopColor="#22a6c4" />
        <stop offset="1" stopColor={SAI_INK} />
      </radialGradient>
      <motion.g style={{ originX: "50%", originY: "50%" }} initial={false} animate={{ scaleY: lids }} transition={{ duration: 0.08 }}>
        <ellipse cx={x} cy={y} rx={rx} ry={ry} fill={`url(#${id})`} />
        <motion.g style={{ x: gaze.x, y: gaze.y }}>
          <ellipse cx={x + 1.1} cy={y - 1.9} rx={1.15} ry={1.4} fill="#fff" />
          <circle cx={x - 1.2} cy={y + 1.9} r={0.5} fill="#fff" opacity={0.8} />
        </motion.g>
      </motion.g>
      <path d={MOUTH[mood]} fill="none" stroke={SAI_INK} strokeOpacity={0.82} strokeWidth={1.8} strokeLinecap="round" />
    </svg>
  );
}

function Figure({ mood, still, gaze, alive, sharp }: { mood: MascotMood; still: boolean; gaze: ReturnType<typeof useGaze>; alive: boolean; sharp: boolean }) {
  const blink = useBlink(!still && mood !== "sleepy");
  const airborne = (mood === "happy" || mood === "push") && !still;
  const live = (name: string) => `${FILL} block ${alive ? name : ""}`;
  return (
    <span className="relative block h-full w-full" aria-hidden>
      <motion.span
        className="absolute left-[4%] top-[92%] block h-[8%] w-[62%] rounded-[50%] bg-[radial-gradient(closest-side,rgba(0,0,0,0.6),transparent)]"
        initial={false} animate={{ scaleX: airborne ? [1, 1.08, 0.7, 1.05, 1] : 1 }} transition={bodyTransition(mood)}
      />
      <motion.span className={`${FILL} block`} style={{ originX: 0.4, originY: 1 }} initial={false} animate={still ? BODY.idle : BODY[mood]} transition={bodyTransition(mood)}>
        <Part part="farBack" sharp={sharp} />
        <Part part="farFront" sharp={sharp} />
        <span className={live("sai-tail")} style={origin(JOINT.tail)}><Part part="tail" sharp={sharp} /></span>
        <span className={live("sai-breath")} style={origin([28, 66])}><Part part="body" sharp={sharp} /></span>
        <Part part="nearBack" sharp={sharp} />
        <Part part="nearFront" sharp={sharp} />
        <motion.span className={`${FILL} block`} style={pivot(JOINT.neck)} initial={false} animate={{ rotate: still ? 0 : HEAD[mood] }} transition={bodyTransition(mood)}>
          <span className={live("sai-nod")} style={origin(JOINT.neck)}>
            <Part part="head" sharp={sharp} />
            <motion.span className={`${FILL} block`} style={pivot(JOINT.ear)} initial={false} animate={{ rotate: still ? 0 : EAR[mood] }} transition={isSequence(mood) && mood !== "worried" ? { duration: 0.74, ease: EASE.standard } : { ...SPRING.playful, damping: 12 }}>
              <span className={live("sai-ear")} style={origin(JOINT.ear)}><Part part="ear" sharp={sharp} /></span>
            </motion.span>
            {/* Boynuzun ışığı: ilgiyle artar, uykuda söner */}
            <motion.span
              className="absolute left-[58%] top-0 block aspect-square w-[52%] rounded-full bg-[radial-gradient(closest-side,rgba(103,232,249,0.55),transparent)]"
              initial={false} animate={{ opacity: GLOW[mood] }} transition={{ duration: 0.4 }}
            />
            <Part part="horn" sharp={sharp} />
            <Face mood={mood} blink={blink} gaze={gaze} />
          </span>
        </motion.span>
      </motion.span>
    </span>
  );
}

function TalkingSai({ label, className, onTap, children }: { label: string; className: string; onTap: () => void; children: ReactNode }) {
  const { speak, node } = useSaiBubble();
  return (
    <>
      <button type="button" aria-label={label} data-feedback="select" onClick={(e) => { onTap(); speak(e.currentTarget); }} className={`inline-block rounded-2xl ${className}`}>
        {children}
      </button>
      {node}
    </>
  );
}

/** label verilirse dokunulabilir düğme olur ve konuşur; verilmezse süstür ve ekran okuyucudan gizlenir. */
export function Mascot({ mood: base = "idle", size = 72, label, className = "" }: {
  mood?: MascotMood; size?: number; label?: string; className?: string;
}) {
  const enabled = useFeedbackPreferences((s) => s.mascotEnabled);
  const still = useCalmMotion();
  const { mood, react } = useMascotMood(base);
  const gaze = useGaze(enabled && !still);
  const alive = size >= ALIVE_FROM && !still;
  if (!enabled) return null;

  const figure = (
    <span ref={gaze.ref} className="block" style={{ width: size * 1.06, height: (size * 1.06 * VIEW.h) / VIEW.w }} data-mascot-mood={mood}>
      <Figure mood={mood} still={still} gaze={gaze} alive={alive} sharp={size >= DETAIL_FROM} />
    </span>
  );
  if (!label) return <span className={`inline-block ${className}`} aria-hidden>{figure}</span>;
  return <TalkingSai label={label} className={className} onTap={() => react("happy")}>{figure}</TalkingSai>;
}
