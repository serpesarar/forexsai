"use client";

/** Uygulamanın tek geri bildirim motoru: `feedback.emit("success")`. */
import { useEffect, useRef } from "react";
import { hapticImpact, hapticNotification, hapticSelection, sinceLastHaptic } from "@/lib/mobile/nativeBridge";
import { useMobileStore } from "@/lib/mobile/mobileStore";
import { playCue } from "./audio";
import { createFeedbackEngine } from "./engine";
import { isWithinQuietHours, useFeedbackPreferences } from "./preferences";
import type { HapticName } from "./tokens";

/** Bileşen kendi titreşimini az önce verdiyse motor ikincisini eklemez. */
const HAPTIC_OVERLAP_MS = 80;

const HAPTIC_OUTPUT: Record<HapticName, () => Promise<void>> = {
  selection: hapticSelection,
  press: () => hapticImpact("light"),
  firm: () => hapticImpact("medium"),
  success: () => hapticNotification("success"),
  warning: () => hapticNotification("warning"),
  error: () => hapticNotification("error"),
};

function soundAllowed(): boolean {
  if (!useFeedbackPreferences.getState().soundEnabled || document.hidden) return false;
  const { quietHoursEnabled, quietStart, quietEnd } = useMobileStore.getState().pushPreferences;
  return !(quietHoursEnabled && isWithinQuietHours(new Date(), quietStart, quietEnd));
}

export const feedback = createFeedbackEngine({
  now: () => performance.now(),
  soundAllowed,
  hapticAllowed: () => useMobileStore.getState().hapticsEnabled && !document.hidden && sinceLastHaptic() > HAPTIC_OVERLAP_MS,
  playSound: (cue, gain) => playCue(cue, gain * useFeedbackPreferences.getState().volume),
  vibrate: (cue) => void HAPTIC_OUTPUT[cue]().catch(() => {}),
  schedule: (fn, ms) => void window.setTimeout(fn, ms),
});

/** Pencere açılınca ve kapanınca (Esc, arka plan, düğme) aynı iki sesi verir. */
export function useOverlayFeedback(open: boolean): void {
  const prev = useRef(false);
  useEffect(() => {
    if (prev.current === open) return;
    prev.current = open;
    feedback.emit(open ? "open" : "close");
  }, [open]);
}
