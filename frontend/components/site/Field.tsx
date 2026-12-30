"use client";

import { useId, useState, type InputHTMLAttributes, type ReactNode } from "react";
import { AlertCircle, CheckCircle2, Eye, EyeOff } from "lucide-react";
import { useSiteCopy } from "@/lib/site";

export const INPUT =
  "h-[52px] w-full rounded-2xl border border-line/[0.14] bg-well px-4 text-[16px] text-ink placeholder:text-ink-3 transition-colors hover:border-line/25 focus:border-brand focus:ring-2 focus:ring-brand/40";

interface FieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  hint?: string;
  note?: string;
  aside?: ReactNode;
  /** Kutunun içinde, sağda duran düğme */
  trailing?: ReactNode;
}

export function Field({ label, hint, note, aside, trailing, className = "", ...input }: FieldProps) {
  const id = useId();
  return (
    <div>
      <div className="mb-2 flex items-baseline justify-between gap-3 text-[14px]">
        <label htmlFor={id} className="font-medium text-ink">
          {label}{note && <span className="font-normal text-ink-2"> ({note})</span>}
        </label>
        {aside}
      </div>
      <div className="relative">
        <input id={id} aria-describedby={hint ? `${id}-hint` : undefined} className={`${INPUT} ${className}`} {...input} />
        {trailing}
      </div>
      {hint && <p id={`${id}-hint`} className="mt-1.5 text-[14px] text-ink-2">{hint}</p>}
    </div>
  );
}

export function PasswordField(props: FieldProps) {
  const { auth } = useSiteCopy();
  const [visible, setVisible] = useState(false);
  const Icon = visible ? EyeOff : Eye;
  return (
    <Field {...props} type={visible ? "text" : "password"} className="pr-14" trailing={
      <button
        type="button"
        onClick={() => setVisible((v) => !v)}
        aria-label={visible ? auth.hidePassword : auth.showPassword}
        className="absolute right-1 top-1/2 flex -translate-y-1/2 h-11 w-11 items-center justify-center rounded-lg text-ink-2 transition-colors hover:text-ink"
      >
        <Icon size={20} aria-hidden />
      </button>
    } />
  );
}

export function Notice({ tone, children }: { tone: "error" | "success"; children: ReactNode }) {
  const Icon = tone === "error" ? AlertCircle : CheckCircle2;
  const color = tone === "error" ? "border-down/30 bg-down/10 text-down" : "border-up/30 bg-up/10 text-up";
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`flex gap-2.5 rounded-2xl border px-3.5 py-3 text-[14px] leading-5 ${color}`}>
      <Icon size={17} className="mt-px shrink-0" aria-hidden />
      <span>{children}</span>
    </div>
  );
}
