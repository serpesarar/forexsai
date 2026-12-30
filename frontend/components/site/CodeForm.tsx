"use client";

import { useEffect, useState } from "react";
import { feedback } from "@/lib/feedback";
import { useI18n } from "@/lib/i18n";
import { authErrorText, useSiteCopy } from "@/lib/site";
import { postAuth } from "@/lib/site/authApi";
import { Button } from "./Button";
import { INPUT, Notice } from "./Field";

const CODE_LENGTH = 6;
const RESEND_WAIT_S = 60;

interface CodeFormProps {
  email: string;
  /** Kod az önce gönderildiyse yeniden gönderme düğmesi 60 sn bekler. */
  justSent: boolean;
  onVerified: () => void | Promise<void>;
}

export function CodeForm({ email, justSent, onVerified }: CodeFormProps) {
  const copy = useSiteCopy();
  const { locale } = useI18n();
  const { code: text } = copy.auth;
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resent, setResent] = useState(false);
  const [wait, setWait] = useState(justSent ? RESEND_WAIT_S : 0);

  useEffect(() => {
    if (wait <= 0) return;
    const timer = setTimeout(() => setWait((s) => s - 1), 1000);
    return () => clearTimeout(timer);
  }, [wait]);

  const verify = async (value: string) => {
    if (busy || value.length !== CODE_LENGTH) return;
    setBusy(true);
    setError(null);
    setResent(false);
    const reply = await postAuth("verify-otp", { email, otp_code: value });
    if (reply.ok) {
      feedback.emit("success");
      await onVerified();
    } else {
      feedback.emit("error");
      setCode("");
      setError(reply.code);
    }
    setBusy(false);
  };

  const resend = async () => {
    setError(null);
    setResent(false);
    setWait(RESEND_WAIT_S);
    const reply = await postAuth("resend-verification", { email, language: locale });
    if (reply.ok) return setResent(true);
    setError(reply.code);
    if (reply.code !== "RESEND_TOO_SOON") setWait(0);
  };

  return (
    <form
      className="space-y-5"
      onSubmit={(e) => {
        e.preventDefault();
        void verify(code);
      }}
    >
      {error && <Notice tone="error">{authErrorText(copy, error)}</Notice>}
      {resent && <Notice tone="success">{text.resent}</Notice>}
      <div>
        <label htmlFor="dogrulama-kodu" className="mb-2 block text-[14px] font-medium text-ink">{text.label}</label>
        <input
          id="dogrulama-kodu"
          autoFocus
          inputMode="numeric"
          autoComplete="one-time-code"
          value={code}
          placeholder="000000"
          onChange={(e) => {
            const next = e.target.value.replace(/\D/g, "").slice(0, CODE_LENGTH);
            setCode(next);
            void verify(next);
          }}
          className={`${INPUT} !h-16 text-center !text-[28px] tracking-[0.35em] tabular-nums`}
        />
      </div>
      <Button type="submit" size="lg" loading={busy} disabled={code.length !== CODE_LENGTH} className="w-full">
        {busy ? text.submitting : text.submit}
      </Button>
      <p className="text-[14px] leading-6 text-ink-2">{text.spam}</p>
      <Button variant="secondary" disabled={wait > 0} onClick={resend} className="w-full tabular-nums">
        {wait > 0 ? text.resendIn.replace("{s}", String(wait)) : text.resend}
      </Button>
    </form>
  );
}

export function CodeLead({ email }: { email: string }) {
  const { auth } = useSiteCopy();
  return <>{auth.code.sentTo} <span className="break-all font-medium text-ink">{email}</span></>;
}
