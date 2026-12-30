"use client";

import type { ReactNode } from "react";

export function Switch({ checked, label, onChange }: { checked: boolean; label: string; onChange: (v: boolean) => void }) {
  return (
    <button type="button" role="switch" aria-checked={checked} aria-label={label} onClick={() => onChange(!checked)}
      className="flex h-11 w-[60px] shrink-0 items-center justify-center rounded-full">
      <span className={`block h-8 w-[52px] rounded-full p-1 transition-colors ${checked ? "bg-brand" : "bg-ink-4"}`}>
        <span className={`block h-6 w-6 rounded-full transition-transform ${checked ? "translate-x-5 bg-canvas" : "translate-x-0 bg-ink"}`} />
      </span>
    </button>
  );
}

export function SettingRow({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 px-6 py-4">
      <div className="min-w-0">
        <p className="text-[16px] font-medium text-ink">{title}</p>
        {hint && <p className="mt-0.5 text-[15px] leading-6 text-ink-2">{hint}</p>}
      </div>
      {children}
    </div>
  );
}
