"use client";

import { Volume2, VolumeX } from "lucide-react";
import { useNeuralLocale } from "@/components/neural/i18n";
import { unlockAudio } from "@/lib/feedback/audio";
import { useFeedbackPreferences } from "@/lib/feedback/preferences";

/** Oturum açmadan da erişilen hızlı ses anahtarı. */
export function SoundToggle() {
  const { L } = useNeuralLocale();
  const { soundEnabled, update } = useFeedbackPreferences();
  const Icon = soundEnabled ? Volume2 : VolumeX;
  const label = L("Arayüz sesleri", "Interface sounds");
  return (
    <button
      type="button"
      role="switch"
      aria-checked={soundEnabled}
      aria-label={label}
      title={label}
      onClick={() => {
        if (!soundEnabled) unlockAudio();
        update({ soundEnabled: !soundEnabled });
      }}
      className="flex !min-h-0 h-7 w-7 items-center justify-center rounded-[8px] text-ink-3 transition-colors hover:bg-raised hover:text-ink"
    >
      <Icon className="h-3.5 w-3.5" aria-hidden />
    </button>
  );
}
