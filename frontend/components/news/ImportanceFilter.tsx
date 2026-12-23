"use client";

import { IMPORTANCE_LEVELS, type NewsImportance } from "@/lib/api/newsReactions";

import { IMPORTANCE } from "./newsImpactStyle";

const TEXT: Record<NewsImportance, string> = { critical: "Yalnız kritik", high: "Yüksek ve üstü", medium: "Orta ve üstü", low: "Hepsi" };

export default function ImportanceFilter({ value, onChange }: { value: NewsImportance; onChange: (v: NewsImportance) => void }) {
  return (
    <div role="group" aria-label="Önem seviyesi" className="flex flex-wrap gap-1">
      {IMPORTANCE_LEVELS.map((level) => (
        <button key={level} type="button" aria-pressed={value === level} title={IMPORTANCE[level].hint} onClick={() => onChange(level)}
          className={`rounded px-2 py-1 text-xs ${value === level ? "bg-blue-600 text-white" : "bg-slate-800 text-slate-300 hover:bg-slate-700"}`}>
          {TEXT[level]}
        </button>
      ))}
    </div>
  );
}
