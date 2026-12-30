"use client";

import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { CORE_MARKETS } from "@/lib/api/market";
import { useI18n } from "@/lib/i18n";
import { useSiteCopy } from "@/lib/site";

/** Uydurma örnekler; kartın üstünde de öyle yazar. */
const SAMPLES = [
  { code: "NDX.INDX", up: true, agree: 5, entry: 27640, targets: [27900, 28085, 28275], stop: 27480, path: "0,34 12,30 24,31 36,25 48,27 60,20 72,22 84,15 96,17 108,10 120,12 132,6" },
  { code: "XAUUSD", up: true, agree: 4, entry: 3536.4, targets: [3552, 3571, 3589], stop: 3519, path: "0,30 12,32 24,26 36,28 48,22 60,25 72,18 84,21 96,14 108,16 120,11 132,8" },
  { code: "GDAXI.INDX", up: false, agree: 4, entry: 26640, targets: [26505, 26365, 26225], stop: 26765, path: "0,8 12,12 24,10 36,16 48,14 60,20 72,18 84,25 96,23 108,29 120,27 132,33" },
  { code: "USOIL.FOREX", up: true, agree: 5, entry: 77.6, targets: [78.3, 78.95, 79.6], stop: 77.05, path: "0,32 12,28 24,30 36,24 48,26 60,19 72,23 84,16 96,18 108,12 120,14 132,7" },
];
const HOLD_MS = 5200;

export function SampleSignal({ still }: { still: boolean }) {
  const { locale } = useI18n();
  const { figure, landing } = useSiteCopy();
  const [index, setIndex] = useState(0);
  const [picked, setPicked] = useState(false);

  // Ziyaretçi birini seçtiyse kart artık kendiliğinden değişmez
  useEffect(() => {
    if (still || picked) return;
    const timer = setInterval(() => setIndex((i) => (i + 1) % SAMPLES.length), HOLD_MS);
    return () => clearInterval(timer);
  }, [still, picked]);

  const s = SAMPLES[index];
  const nameOf = (code: string) => CORE_MARKETS.find((m) => m.code === code)?.name[locale === "tr" ? 0 : 1] ?? code;
  const num = (v: number) => v.toLocaleString(locale === "tr" ? "tr-TR" : "en-US", v < 1000 ? { minimumFractionDigits: 2 } : undefined);
  const tone = s.up ? "text-up" : "text-down";
  const rows = [
    [figure.entry, num(s.entry), "text-ink"],
    [figure.stop, num(s.stop), "text-warn"],
    ...s.targets.map((t, i) => [`${figure.target} ${i + 1}`, num(t), tone]),
  ];

  return (
    <div style={{ perspective: 1000 }}>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={s.code}
          initial={{ opacity: 0, y: 34, rotateX: -16 }}
          animate={{ opacity: 1, y: 0, rotateX: 0 }}
          exit={{ opacity: 0, y: -26, rotateX: 12 }}
          transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
          className="rounded-3xl border border-line/20 bg-panel p-6 md:p-8"
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="text-[14px] text-ink-2">{landing.signalSample}</p>
              <h3 className="mt-1 font-display !text-[26px] !font-bold text-ink">{nameOf(s.code)}</h3>
            </div>
            <span className={`rounded-xl border border-current px-3.5 py-2 text-[17px] font-bold ${tone}`}>{s.up ? "▲" : "▼"} {s.up ? figure.buy : figure.sell}</span>
          </div>
          <svg viewBox="0 0 132 40" className={`mt-6 h-20 w-full ${tone}`} preserveAspectRatio="none" aria-hidden>
            <polyline points={s.path} fill="none" stroke="currentColor" strokeWidth={2.5} strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
          </svg>
          <div className="mt-6 flex items-center gap-1.5" aria-hidden>
            {Array.from({ length: 6 }, (_, i) => (
              <motion.span
                key={i}
                initial={{ scaleX: 0 }}
                animate={{ scaleX: 1 }}
                transition={{ delay: 0.2 + i * 0.09, duration: 0.3 }}
                className={`h-2 flex-1 origin-left ${i < s.agree ? (s.up ? "bg-up" : "bg-down") : "bg-overlay"}`}
              />
            ))}
          </div>
          <p className="mt-2.5 text-[15px] text-ink-2">{s.agree}/6 {landing.agree}</p>
          <dl className="mt-6 grid grid-cols-2 gap-x-6 gap-y-3 text-[16px] tabular-nums">
            {rows.map(([label, value, color]) => (
              <div key={label} className="flex flex-wrap items-baseline justify-between gap-x-3 border-b border-line/15 pb-2.5 last:col-span-2">
                <dt className="text-ink-2">{label}</dt>
                <dd className={`font-semibold ${color}`}>{value}</dd>
              </div>
            ))}
          </dl>
        </motion.div>
      </AnimatePresence>
      <div className="mt-3 flex justify-center">
        {SAMPLES.map(({ code }, i) => (
          <button
            key={code}
            type="button"
            aria-label={`${landing.show} ${nameOf(code)}`}
            aria-pressed={i === index}
            onClick={() => { setIndex(i); setPicked(true); }}
            className="flex h-11 w-11 items-center justify-center rounded-full"
          >
            <span className={`h-2 rounded-full transition-all duration-300 ${i === index ? "w-7 bg-brand" : "w-2 bg-ink-4"}`} />
          </button>
        ))}
      </div>
    </div>
  );
}
