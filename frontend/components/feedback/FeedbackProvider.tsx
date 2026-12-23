"use client";

/** Geri bildirim motorunu uygulamaya bağlar: dokunuşlar, bağlantı durumu, bildirimler, hareket tercihi. */
import { MotionConfig } from "framer-motion";
import { useEffect, type ReactNode } from "react";
import { feedback } from "@/lib/feedback";
import { unlockAudio } from "@/lib/feedback/audio";
import { markGesture } from "@/lib/feedback/gesture";
import { playPressRelease } from "@/lib/feedback/press";
import { readControl, resolveControlEvent } from "@/lib/feedback/dom";
import { useFeedbackPreferences } from "@/lib/feedback/preferences";
import { DURATION, EASE } from "@/lib/feedback/tokens";
import { useMobileStore } from "@/lib/mobile/mobileStore";

/** Bu süre içinde bileşen kendi olayını yayınladıysa genel dokunuş eklenmez. */
const HANDLED_MS = 60;

function useInteractionFeedback() {
  useEffect(() => {
    const unlock = () => {
      if (useFeedbackPreferences.getState().soundEnabled) unlockAudio();
    };
    const onClick = (e: MouseEvent) => {
      markGesture();
      const before = readControl(e.target);
      if (!before) return;
      playPressRelease(before.el);
      // Bileşenin kendi işleyicisi önce çalışsın, sonuç durumu ondan sonra okunsun
      window.setTimeout(() => {
        if (feedback.sinceLast() > HANDLED_MS) feedback.emit(resolveControlEvent(before));
      }, 0);
    };
    const opts = { capture: true, passive: true } as const;
    document.addEventListener("pointerup", unlock, opts);
    document.addEventListener("keydown", unlock, opts);
    document.addEventListener("click", onClick, opts);
    return () => {
      document.removeEventListener("pointerup", unlock, opts);
      document.removeEventListener("keydown", unlock, opts);
      document.removeEventListener("click", onClick, opts);
    };
  }, []);
}

/** Bağlantı koptu / geri geldi ve uygulama içi bildirim. */
function useSystemFeedback() {
  useEffect(
    () =>
      useMobileStore.subscribe((s, prev) => {
        if (prev.isOnline && !s.isOnline) feedback.emit("warning");
        else if (s.justReconnected && !prev.justReconnected) feedback.emit("success");
        if (s.activeBanner && s.activeBanner.id !== prev.activeBanner?.id) feedback.emit("notify");
      }),
    [],
  );
}

export function FeedbackProvider({ children }: { children: ReactNode }) {
  const motion = useFeedbackPreferences((s) => s.motion);
  useInteractionFeedback();
  useSystemFeedback();

  useEffect(() => {
    void useFeedbackPreferences.persist.rehydrate();
  }, []);
  useEffect(() => {
    document.documentElement.dataset.motion = motion;
  }, [motion]);

  return (
    <MotionConfig
      reducedMotion={motion === "reduced" ? "always" : "user"}
      transition={{ duration: DURATION.base, ease: EASE.enter }}
    >
      {children}
    </MotionConfig>
  );
}
