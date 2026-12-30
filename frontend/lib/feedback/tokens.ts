/**
 * Hareket, ses ve titreşim token'ları: geri bildirimin tek kaynağı.
 *
 * Her olay (FeedbackEvent) aynı zaman çizelgesini paylaşan üç kanala açılır. Yeni bir geri bildirim gerekiyorsa
 * bileşene ses veya titreşim yazılmaz, buraya olay eklenir.
 *
 * Bilinçli sınır: kâr, zarar, sinyal yönü veya fiyat hareketi olay DEĞİLDİR. İşlem sonucunu kutlayan ses ve
 * hareket risk almayı teşvik eder.
 */

/* ── Hareket ─────────────────────────────────────────────────────────────── */

/** Saniye. CSS karşılıkları motion.css içinde (--fx-dur-*); test ikisini eşit tutar. */
export const DURATION = { instant: 0.09, quick: 0.16, base: 0.24, slow: 0.42 } as const;

/** Slow-in / slow-out eğrileri. */
export const EASE = {
  standard: [0.4, 0, 0.2, 1],
  enter: [0.22, 1, 0.36, 1],
  exit: [0.4, 0, 1, 1],
} as const;

/** Fizik tabanlı yaylar. Sönüm oranı: snappy 0,90 · gentle 0,97 · playful 0,50 (yalnız maskot). */
export const SPRING = {
  snappy: { type: "spring", stiffness: 520, damping: 41, mass: 1 },
  gentle: { type: "spring", stiffness: 260, damping: 31, mass: 1 },
  playful: { type: "spring", stiffness: 380, damping: 19.5, mass: 1 },
} as const;

/* ── Ses ─────────────────────────────────────────────────────────────────── */

/** Kimlik: re majör pentatonik, yumuşak cam tını. Uyarı ve hata aynı ailenin pes notalarını kullanır. */
export const NOTE = {
  F4: 349.23, D4: 293.66, A4: 440, B4: 493.88, D5: 587.33, E5: 659.25, Fs5: 739.99, A5: 880, D6: 1174.66,
} as const;
export type NoteName = keyof typeof NOTE;

/** Ses hiyerarşisi: önem arttıkça yükselir. */
export const LEVEL = { whisper: 0.05, low: 0.09, medium: 0.14, high: 0.18 } as const;

export interface AudioCue {
  /** [nota, başlangıç ms] */
  notes: [NoteName, number][];
  /** Tek notanın sönüm süresi (ms) */
  decay: number;
  level: number;
}

export const AUDIO = {
  tick: { notes: [["D5", 0]], decay: 45, level: LEVEL.whisper },
  on: { notes: [["A4", 0], ["D5", 55]], decay: 110, level: LEVEL.low },
  off: { notes: [["D5", 0], ["A4", 55]], decay: 110, level: LEVEL.low },
  open: { notes: [["D5", 0], ["A5", 50]], decay: 130, level: LEVEL.low },
  close: { notes: [["A5", 0], ["D5", 50]], decay: 110, level: LEVEL.low },
  success: { notes: [["D5", 0], ["Fs5", 70], ["A5", 140]], decay: 220, level: LEVEL.medium },
  remove: { notes: [["B4", 0], ["A4", 60], ["D4", 120]], decay: 150, level: LEVEL.low },
  warning: { notes: [["E5", 0], ["E5", 130]], decay: 140, level: LEVEL.medium },
  error: { notes: [["F4", 0], ["D4", 110]], decay: 240, level: LEVEL.high },
  notify: { notes: [["A5", 0], ["D6", 90]], decay: 280, level: LEVEL.medium },
} satisfies Record<string, AudioCue>;
export type AudioName = keyof typeof AUDIO;

/** Zarf: tıkırtı çıkarmayan yumuşak giriş (ms). */
export const ATTACK_MS = 7;

/* ── Titreşim ────────────────────────────────────────────────────────────── */

export const HAPTIC_NAMES = ["selection", "press", "firm", "success", "warning", "error"] as const;
export type HapticName = (typeof HAPTIC_NAMES)[number];

/** Web titreşimi (ms aç/kapa). Success, warning ve error elle ayırt edilebilir üç ayrı desendir. */
export const WEB_VIBRATION: Record<HapticName, number[]> = {
  selection: [5],
  press: [8],
  firm: [16],
  success: [10, 50, 18],
  warning: [16, 90, 16],
  error: [24, 40, 24, 40, 32],
};

/* ── Olaylar ─────────────────────────────────────────────────────────────── */

export type MascotMood = "idle" | "curious" | "happy" | "worried" | "sleepy" | "push";

export interface FeedbackSpec {
  /** 0 sıradan dokunuş, 3 kritik. Yakın aralıkta gelen düşük öncelikli olay susar. */
  priority: 0 | 1 | 2 | 3;
  /** Aynı olay bu süreden sık tekrarlanamaz (ms). */
  minGap: number;
  audio?: { cue: AudioName; at: number };
  haptic?: { cue: HapticName; at: number };
  /** Maskotun tepkisi ve vuruş anı */
  mascot?: { mood: MascotMood; at: number };
}

export const FEEDBACK = {
  tap: { priority: 0, minGap: 40, haptic: { cue: "press", at: 0 } },
  select: { priority: 0, minGap: 60, audio: { cue: "tick", at: 0 }, haptic: { cue: "selection", at: 0 } },
  toggleOn: { priority: 1, minGap: 80, audio: { cue: "on", at: 0 }, haptic: { cue: "firm", at: 0 } },
  toggleOff: { priority: 1, minGap: 80, audio: { cue: "off", at: 0 }, haptic: { cue: "press", at: 0 } },
  open: { priority: 1, minGap: 120, audio: { cue: "open", at: 0 }, haptic: { cue: "press", at: 0 }, mascot: { mood: "curious", at: 0 } },
  close: { priority: 1, minGap: 120, audio: { cue: "close", at: 0 }, haptic: { cue: "selection", at: 0 } },
  success: { priority: 2, minGap: 400, audio: { cue: "success", at: 0 }, haptic: { cue: "success", at: 0 }, mascot: { mood: "happy", at: 0 } },
  remove: { priority: 2, minGap: 200, audio: { cue: "remove", at: 0 }, haptic: { cue: "firm", at: 0 } },
  warning: { priority: 2, minGap: 600, audio: { cue: "warning", at: 0 }, haptic: { cue: "warning", at: 0 }, mascot: { mood: "worried", at: 0 } },
  error: { priority: 3, minGap: 600, audio: { cue: "error", at: 0 }, haptic: { cue: "error", at: 0 }, mascot: { mood: "worried", at: 0 } },
  notify: { priority: 2, minGap: 3000, audio: { cue: "notify", at: 0 }, haptic: { cue: "success", at: 0 }, mascot: { mood: "curious", at: 0 } },
} satisfies Record<string, FeedbackSpec>;
export type FeedbackEvent = keyof typeof FEEDBACK;
export const FEEDBACK_EVENTS = Object.keys(FEEDBACK) as FeedbackEvent[];
