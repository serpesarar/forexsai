"use client";

/** Sayfanın dört resmi: oylama, saati belli risk, kırılan destek, kayıt. Hepsi aynı Sai'den ve birkaç mumdan kurulur; ekranda değilken durur. */
import { motion, useInView } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { Mascot } from "@/components/feedback/Mascot";
import { useCalmMotion } from "@/lib/useCalmMotion";
import type { MascotMood } from "@/lib/feedback/tokens";

const UP = "#22dda0";
const DOWN = "#ff5c6e";
const SKY = [
  "radial-gradient(ellipse at 50% 60%, #1a2450, #070b16 70%)",
  "radial-gradient(ellipse at 72% 40%, #3d2c10, #070b16 60%)",
  "radial-gradient(ellipse at 70% 20%, #3b1320, #070b16 65%)",
  "radial-gradient(ellipse at 40% 100%, #0f3d45, #070b16 70%)",
];

/** Yüzdeyle yerleşen mum: x orta, y üst kenar, h gövde boyu */
function Bar({ x, y, h, up, w = 3.4, dim = 1 }: { x: number; y: number; h: number; up: boolean; w?: number; dim?: number }) {
  const color = up ? UP : DOWN;
  return (
    <g opacity={dim}>
      <path d={`M${x} ${y - 4}V${y + h + 4}`} stroke={color} strokeWidth={0.6} />
      <rect x={x - w / 2} y={y} width={w} height={h} rx={0.8} fill={color} />
    </g>
  );
}

const VOTERS = [[14, 30], [30, 14], [50, 8], [70, 14], [86, 30], [92, 50]] as const;
const HEX = "M0 -5.4 L4.7 -2.7 V2.7 L0 5.4 L-4.7 2.7 V-2.7Z";
/** [x, üst, boy, yukarı mı] */
type Candle = readonly [number, number, number, 0 | 1];
const CALM: Candle[] = [[40, 36, 4, 1], [46, 35, 3, 0], [52, 36, 4, 1], [58, 35, 3, 1], [64, 35, 4, 0]];
const BROKEN: Candle[] = [[46, 24, 9, 0], [53, 29, 6, 1], [60, 27, 9, 0], [67, 31, 5, 1], [74, 29, 14, 0], [81, 42, 13, 0]];
/** Sonuçlar: kazanan da kaybeden de aynı boyda */
const RESULTS = [1, 0, 1, 1, 0, 1, 0, 0, 1, 1, 0, 1];

export function SaiScene({ index }: { index: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const still = useCalmMotion();
  const seen = useInView(ref, { amount: 0.35 });
  const [beat, setBeat] = useState(0);
  // Sai resimle birlikte büyür küçülür; ölçüler 560 px genişliğe göre yazıldı
  const [scale, setScale] = useState(1);
  useEffect(() => {
    if (!ref.current) return;
    const sizes = new ResizeObserver(([entry]) => setScale(entry.contentRect.width / 560));
    sizes.observe(ref.current);
    return () => sizes.disconnect();
  }, []);
  useEffect(() => {
    if (!seen || still) return;
    const timer = window.setInterval(() => setBeat((n) => n + 1), 1500);
    return () => window.clearInterval(timer);
  }, [seen, still]);
  const odd = beat % 2 === 1;
  const run = seen && !still;

  const sai = (mood: MascotMood, size: number, at: string) => (
    <div className={`absolute ${at}`}><Mascot size={size * scale} mood={mood} /></div>
  );

  return (
    <div ref={ref} aria-hidden className="relative aspect-[4/3] w-full overflow-hidden rounded-[32px] border border-line/15" style={{ background: SKY[index] }}>
      <svg viewBox="0 0 100 75" className="absolute inset-0 h-full w-full">
        {index !== 0 && <path d="M0 62 Q30 59 55 62 T100 60 V75 H0Z" fill="#0a1220" />}
        {index === 0 && VOTERS.map(([x, y], i) => {
          const agrees = odd ? i !== 5 : i % 2 === 0;
          return (
            <g key={x}>
              <path d={`M50 48L${x} ${y}`} stroke={agrees ? "#22d3ee" : "#54607e"} strokeWidth={0.4} strokeDasharray={agrees ? undefined : "1.2 1.6"} opacity={0.6} />
              <g transform={`translate(${x} ${y})`}>
                <path d={HEX} fill={agrees ? "#0e4a59" : "#161c2e"} stroke={agrees ? "#22d3ee" : "#54607e"} strokeWidth={0.7} />
                <path d={agrees ? "M-1.8 0.9L0 -1.1L1.8 0.9" : "M-1.8 0H1.8"} fill="none" stroke={agrees ? "#a5f3fc" : "#8b97b5"} strokeWidth={0.9} strokeLinecap="round" />
              </g>
            </g>
          );
        })}
        {index === 1 && (
          <>
            {CALM.map(([x, y, h, up]) => <Bar key={x} x={x} y={y} h={h} up={!!up} />)}
            <motion.g initial={false} animate={{ opacity: odd ? 1 : 0.55 }} transition={{ duration: 1 }}>
              <rect x={72} y={8} width={14} height={52} fill="#f5b942" opacity={0.12} />
              <path d="M79 15V60" stroke="#f5b942" strokeWidth={0.6} strokeDasharray="1.6 1.6" />
            </motion.g>
            <circle cx={79} cy={12} r={5} fill="#070b16" stroke="#f5b942" strokeWidth={0.9} />
            <motion.path d="M79 12V8.6" stroke="#f5b942" strokeWidth={0.9} strokeLinecap="round" style={{ originX: "50%", originY: "100%" }}
              initial={false} animate={run ? { rotate: 360 } : { rotate: 0 }} transition={run ? { duration: 6, repeat: Infinity, ease: "linear" } : undefined} />
            <path d="M79 12H81.4" stroke="#f5b942" strokeWidth={0.9} strokeLinecap="round" />
          </>
        )}
        {index === 2 && (
          <>
            <path d="M42 38H72" stroke="#22d3ee" strokeWidth={0.7} />
            <path d="M72 38H96" stroke="#ff5c6e" strokeWidth={0.7} strokeDasharray="1.8 1.6" />
            {BROKEN.map(([x, y, h, up], i) => (
              <motion.g key={x} initial={false} animate={{ y: i === 5 && odd ? 2.5 : 0 }} transition={{ duration: 1.1 }}><Bar x={x} y={y} h={h} up={!!up} w={4.2} /></motion.g>
            ))}
          </>
        )}
        {index === 3 && RESULTS.map((won, i) => (
          <motion.rect key={i} x={12 + (i % 6) * 13.2} y={10 + Math.floor(i / 6) * 9} width={10} height={5} rx={1.4} fill={won ? UP : DOWN}
            initial={false} animate={{ opacity: run && i === beat % RESULTS.length ? 1 : 0.62 }} transition={{ duration: 0.5 }} />
        ))}
      </svg>
      {index === 0 && sai(odd ? "curious" : "idle", 170, "bottom-[12%] left-1/2 -translate-x-1/2")}
      {index === 1 && sai("curious", 165, "bottom-[14%] left-[7%]")}
      {index === 2 && sai("idle", 165, "bottom-[14%] left-[6%]")}
      {index === 3 && sai(odd ? "curious" : "idle", 190, "bottom-[13%] left-1/2 -translate-x-1/2")}
    </div>
  );
}
