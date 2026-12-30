"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Fingerprint, Lock } from "lucide-react";
import { Mascot } from "@/components/feedback/Mascot";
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
      <div className="w-full max-w-[340px] rounded-3xl bg-panel p-8 text-center">
        <div className="mb-4 flex justify-center">
          <Mascot size={88} mood={errorMsg ? "worried" : "curious"} />
        </div>

        <h2 className="text-[22px] font-bold text-ink">
          {t.shieldTitle}
        </h2>
        <p className="mt-2 text-[15px] leading-relaxed text-ink-2">
          {t.shieldSubtitle}
        </p>

        {errorMsg && (
          <div role="alert" className="mt-4 rounded-2xl bg-down/10 px-4 py-3 text-[14px] text-down">
            {errorMsg}
          </div>
        )}

        <button
          type="button"
          onClick={handleUnlock}
          disabled={checking}
          className="mt-6 w-full h-12 rounded-full bg-brand hover:bg-brand/90 active:scale-[0.98] text-canvas font-semibold text-[16px] flex items-center justify-center gap-2 transition disabled:opacity-60 cursor-pointer"
        >
          {label === "Face ID" ? <Lock className="w-5 h-5" /> : <Fingerprint className="w-5 h-5" />}
          <span>
            {label ? `${label} ${t.unlockWith}` : t.unlockGeneric}
          </span>
        </button>
      </div>
    </div>
  );
}
