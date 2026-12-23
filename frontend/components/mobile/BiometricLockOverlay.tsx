"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Fingerprint, Lock, ShieldCheck } from "lucide-react";
import { useI18nStore } from "@/lib/i18n/store";
import { checkBiometricCapability, verifyBiometricIdentity } from "@/lib/mobile/nativeBridge";
import { useMobileStore } from "@/lib/mobile/mobileStore";
import { MOBILE_I18N } from "./i18n";

export function BiometricLockOverlay() {
  const { isLocked, biometricLockEnabled, setLocked } = useMobileStore();
  const locale = useI18nStore((s) => s.locale);
  const lang = locale === "en" ? "en" : "tr";
  const t = MOBILE_I18N[lang].biometric;

  const [label, setLabel] = useState<string>("Face ID");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    if (!isLocked) return;
    checkBiometricCapability().then((cap) => {
      if (cap.label !== "None") setLabel(cap.label);
    });
  }, [isLocked]);

  const handleUnlock = useCallback(async () => {
    if (checking) return;
    setChecking(true);
    setErrorMsg(null);
    const ok = await verifyBiometricIdentity({
      title: t.promptTitle,
      subtitle: t.promptSubtitle,
      reason: t.promptReason,
    });
    setChecking(false);
    if (ok) {
      setLocked(false);
    } else {
      setErrorMsg(t.failed);
    }
  }, [checking, setLocked, t.failed, t.promptReason, t.promptSubtitle, t.promptTitle]);

  useEffect(() => {
    if (isLocked && biometricLockEnabled) {
      const timer = setTimeout(() => {
        handleUnlock();
      }, 250);
      return () => clearTimeout(timer);
    }
  }, [isLocked, biometricLockEnabled, handleUnlock]);

  if (!isLocked || !biometricLockEnabled) return null;

  return (
    <div className="fixed inset-0 z-[100] bg-canvas/[0.96] backdrop-blur-2xl flex flex-col items-center justify-center p-6 pt-[env(safe-area-inset-top)] pb-[env(safe-area-inset-bottom)]">
      <div className="w-full max-w-[340px] rounded-[20px] border border-white/[0.08] bg-panel/90 p-7 text-center shadow-[0_24px_64px_rgba(0,0,0,0.65)]">
        <div className="mx-auto w-14 h-14 rounded-2xl bg-info/[0.12] border border-info/30 flex items-center justify-center mb-5">
          <ShieldCheck className="w-7 h-7 text-info" />
        </div>

        <h2 className="text-[18px] font-semibold tracking-tight text-ink">
          {t.shieldTitle}
        </h2>
        <p className="mt-2 text-[13px] leading-[1.55] text-ink-2">
          {t.shieldSubtitle}
        </p>

        {errorMsg && (
          <div className="mt-4 rounded-xl border border-down/30 bg-down/10 px-3 py-2 text-[12px] text-down">
            {errorMsg}
          </div>
        )}

        <button
          type="button"
          onClick={handleUnlock}
          disabled={checking}
          className="mt-6 w-full h-12 rounded-xl bg-action hover:bg-action/90 active:scale-[0.98] text-white font-semibold text-[14px] flex items-center justify-center gap-2 transition disabled:opacity-60 cursor-pointer"
        >
          {label === "Face ID" ? <Lock className="w-4 h-4" /> : <Fingerprint className="w-4 h-4" />}
          <span>
            {label ? `${label} ${t.unlockWith}` : t.unlockGeneric}
          </span>
        </button>
      </div>
    </div>
  );
}
