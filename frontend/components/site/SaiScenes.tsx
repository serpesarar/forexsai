"use client";

/** Hikâyenin altı resmi. Hepsi aynı Sai'den ve birkaç mumdan kurulur; ekranda değilken durur. */
import { motion, useInView } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { Mascot } from "@/components/feedback/Mascot";
import { useCalmMotion } from "@/lib/useCalmMotion";
import type { MascotMood } from "@/lib/feedback/tokens";

const UP = "#22dda0";
const DOWN = "#ff5c6e";
const SKY = [
  "radial-gradient(ellipse at 50% 110%, #12324a, #070b16 70%)",
  "radial-gradient(ellipse at 60% 0%, #3b1320, #070b16 65%)",
  "radial-gradient(ellipse at 50% 0%, #4a1019, #06070d 60%)",
  "radial-gradient(ellipse at 62% 45%, #0e4a59, #060912 62%)",
  "radial-gradient(ellipse at 50% 60%, #1a2450, #070b16 70%)",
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

const FRIENDS = [[14, 30], [30, 14], [50, 8], [70, 14], [86, 30], [92, 50]] as const;
const HEX = "M0 -5.4 L4.7 -2.7 V2.7 L0 5.4 L-4.7 2.7 V-2.7Z";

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

  const sai = (mood: MascotMood, size: number, at: string, horn: "candle" | "plain" | "broken" = "candle") => (
    <div className={`absolute ${at}`}><Mascot size={size * scale} mood={mood} horn={horn} /></div>
  );

  return (
    <div ref={ref} aria-hidden className="relative aspect-[4/3] w-full overflow-hidden rounded-[32px] border border-line/15" style={{ background: SKY[index] }}>
      <svg viewBox="0 0 100 75" className="absolute inset-0 h-full w-full">
        {index !== 4 && <path d="M0 62 Q30 59 55 62 T100 60 V75 H0Z" fill="#0a1220" />}
        {index === 0 && [0, 1, 2].map((i) => (
          <motion.ellipse key={i} cx={50} cy={65} fill="none" stroke="#22d3ee" strokeWidth={0.5} initial={false}
            animate={run ? { rx: [6, 46], ry: [1, 7], opacity: [0.7, 0] } : { rx: 14 + i * 12, ry: 2 + i * 1.7, opacity: 0.4 - i * 0.1 }}
            transition={run ? { duration: 3.6, delay: i * 1.2, repeat: Infinity, ease: "easeOut" } : undefined} />
        ))}
        {index === 1 && (
          <>
            {[[12, 14, 9], [25, 25, 12], [84, 10, 11], [92, 30, 8]].map(([x, y, h], i) => (
              <motion.g key={x} initial={false} animate={run ? { y: [0, 9, 0] } : { y: 0 }} transition={{ duration: 3 + i * 0.5, repeat: Infinity, ease: "easeInOut" }}>
                <Bar x={x} y={y} h={h} up={false} dim={0.55} />
              </motion.g>
            ))}
            <motion.g initial={false} animate={{ y: odd ? -9 : 0 }} transition={{ duration: odd ? 0.5 : 1.3, delay: odd ? 0.16 : 0, ease: odd ? [0.22, 1, 0.36, 1] : [0.5, 0, 0.9, 0.6] }}>
              <Bar x={60.5} y={11} h={14} w={5} up={odd} />
            </motion.g>
          </>
        )}
        {index === 2 && (
          <motion.g initial={false} animate={run ? { y: [0, 1.2, 0] } : { y: 0 }} transition={{ duration: 0.5, repeat: Infinity }}>
            <Bar x={72} y={-14} h={46} w={26} up={false} />
          </motion.g>
        )}
        {index === 3 && Array.from({ length: 12 }, (_, i) => {
          const a = (i / 12) * Math.PI * 2;
          return (
            <motion.path key={i} d={`M${64 + Math.cos(a) * 15} ${29 + Math.sin(a) * 15}L${64 + Math.cos(a) * 21} ${29 + Math.sin(a) * 21}`} stroke="#67e8f9" strokeWidth={0.6} strokeLinecap="round"
              initial={false} animate={{ opacity: odd ? 0.85 : 0.2 }} transition={{ duration: 0.8, delay: (i % 4) * 0.06 }} />
          );
        })}
        {index === 4 && FRIENDS.map(([x, y], i) => {
          const agrees = odd ? i !== 5 : i % 2 === 0;
          return (
            <g key={x}>
              <path d={`M50 48L${x} ${y}`} stroke={agrees ? "#22d3ee" : "#54607e"} strokeWidth={0.4} strokeDasharray={agrees ? undefined : "1.2 1.6"} opacity={0.6} />
              <g transform={`translate(${x} ${y})`}>
                <path d={HEX} fill={agrees ? "#0e4a59" : "#161c2e"} stroke={agrees ? "#22d3ee" : "#54607e"} strokeWidth={0.7} />
                <circle r={1.5} cx={agrees ? 0.9 : -0.9} fill={agrees ? "#a5f3fc" : "#8b97b5"} />
              </g>
            </g>
          );
        })}
        {index === 5 && (
          <>
            {[[44, 40, 7, 1], [50, 36, 6, 1], [56, 33, 7, 0], [62, 29, 8, 1], [68, 26, 6, 1], [74, 25, 7, 0]].map(([x, y, h, up]) => <Bar key={x} x={x} y={y} h={h} up={!!up} />)}
            <motion.path d="M77 29L98 13V47Z" fill="#22d3ee" initial={false} animate={{ opacity: odd ? 0.26 : 0.13 }} transition={{ duration: 1.2 }} />
            <path d="M77 29L98 13M77 29L98 47" stroke="#67e8f9" strokeWidth={0.4} strokeDasharray="1.5 1.5" />
          </>
        )}
      </svg>
      {index === 0 && sai(odd ? "curious" : "idle", 116, "bottom-[13%] left-1/2 -translate-x-1/2", "plain")}
      {index === 1 && sai(odd ? "push" : "idle", 200, "bottom-[14%] left-[27%]", "plain")}
      {index === 2 && sai("worried", 170, "bottom-[14%] left-[16%]", "broken")}
      {index === 3 && sai(odd ? "happy" : "curious", 215, "bottom-[14%] left-[26%]")}
      {index === 4 && sai(odd ? "happy" : "curious", 170, "bottom-[12%] left-1/2 -translate-x-1/2")}
      {index === 5 && sai("curious", 165, "bottom-[14%] left-[8%]")}
    </div>
  );
}
