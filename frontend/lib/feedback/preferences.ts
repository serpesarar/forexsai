"use client";

/** Cihaza özel geri bildirim tercihleri. Titreşim anahtarı mobileStore'da kalır (tek kaynak). */
import { create } from "zustand";
import { persist } from "zustand/middleware";

export type MotionPreference = "system" | "reduced";

export interface FeedbackPreferences {
  soundEnabled: boolean;
  /** 0–1 */
  volume: number;
  motion: MotionPreference;
  mascotEnabled: boolean;
}

interface FeedbackPreferencesState extends FeedbackPreferences {
  update: (partial: Partial<FeedbackPreferences>) => void;
}

export const DEFAULT_FEEDBACK_PREFERENCES: FeedbackPreferences = {
  soundEnabled: true,
  volume: 0.6,
  motion: "system",
  mascotEnabled: true,
};

export const useFeedbackPreferences = create<FeedbackPreferencesState>()(
  persist(
    (set) => ({ ...DEFAULT_FEEDBACK_PREFERENCES, update: (partial) => set(partial) }),
    {
      name: "forexsai-feedback-v1",
      // Sunucu çıktısı varsayılanlarla üretilir; saklanan değer bağlandıktan sonra okunur (hydration farkı olmaz)
      skipHydration: true,
      partialize: ({ soundEnabled, volume, motion, mascotEnabled }) => ({ soundEnabled, volume, motion, mascotEnabled }),
    },
  ),
);

const toMinutes = (hhmm: string) => {
  const [h, m] = hhmm.split(":").map(Number);
  return h * 60 + m;
};

/** Gece yarısını aşan aralıkları da kapsar (23:00–07:00). Bitiş dakikası dahil değildir. */
export function isWithinQuietHours(now: Date, start: string, end: string): boolean {
  const [from, to, t] = [toMinutes(start), toMinutes(end), now.getHours() * 60 + now.getMinutes()];
  if (![from, to].every(Number.isFinite) || from === to) return false;
  return from < to ? t >= from && t < to : t >= from || t < to;
}
