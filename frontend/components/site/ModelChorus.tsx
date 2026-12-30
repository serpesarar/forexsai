"use client";

import { useEffect, useState } from "react";
import { Mascot } from "@/components/feedback/Mascot";
import { useSiteCopy } from "@/lib/site";

/** Basamak yükseklikleri (%). Altı mum yan yana durunca kendisi de bir grafik çizer. */
const STEPS = [16, 34, 24, 48, 38, 60];
const WAKE_MS = 170;

/** Altı model, altı Fitil. Sırayla uyanırlar; dokunulan kendini tek cümleyle anlatır. */
export function ModelChorus() {
  const { home } = useSiteCopy();
  const [selected, setSelected] = useState(0);
  const [awake, setAwake] = useState(0);

  useEffect(() => {
    if (awake >= STEPS.length) return;
    const timer = setTimeout(() => setAwake((n) => n + 1), awake ? WAKE_MS : 400);
    return () => clearTimeout(timer);
  }, [awake]);

  const model = home.models[selected];
  return (
    <div className="overflow-hidden rounded-[32px] bg-panel">
      <div className="px-6 pt-7 sm:px-8" aria-live="polite">
        <p className="font-display text-[22px] font-bold text-ink">{model.name}</p>
        <p className="mt-1.5 min-h-[84px] text-[17px] leading-7 text-ink-2 sm:min-h-[56px]">{model.detail}</p>
      </div>
      <div role="group" aria-label={home.modelsTitle} className="mt-2 grid h-[300px] grid-cols-6 items-end gap-1.5 px-3 sm:gap-2.5 sm:px-6">
        {home.models.map(({ name }, i) => (
          <button
            key={name}
            type="button"
            aria-label={name}
            aria-pressed={i === selected}
            onClick={() => setSelected(i)}
            className="group flex h-full flex-col items-center justify-end rounded-t-2xl focus-visible:-outline-offset-2"
          >
            <Mascot size={76} mood={i >= awake ? "sleepy" : i === selected ? "happy" : "idle"} className="-mb-1.5 max-sm:scale-[0.82] max-sm:origin-bottom" />
            <span
              style={{ height: `${STEPS[i]}%` }}
              className={`w-full rounded-t-2xl transition-colors ${i === selected ? "bg-brand" : "bg-overlay group-hover:bg-ink-4"}`}
            />
          </button>
        ))}
      </div>
      <p className="bg-raised px-6 py-4 text-[15px] text-ink-2 sm:px-8">{home.modelsLead}</p>
    </div>
  );
}
