/**
 * Merkezi geri bildirim motoru: olay → tek zaman çizelgesi → ses, titreşim, hareket.
 *
 * Çıkışlar dışarıdan verilir (FeedbackOutputs), bu yüzden motor tarayıcısız test edilir ve bir kanalın
 * hatası diğerlerini durdurmaz.
 */
import { AUDIO, FEEDBACK, type AudioCue, type FeedbackEvent, type FeedbackSpec, type HapticName } from "./tokens";

export interface FeedbackOutputs {
  now: () => number;
  /** Tercih, sessiz saat ve sekme görünürlüğü burada karara bağlanır. */
  soundAllowed: () => boolean;
  hapticAllowed: () => boolean;
  playSound: (cue: AudioCue, gain: number) => void;
  vibrate: (cue: HapticName) => void;
  schedule: (fn: () => void, ms: number) => void;
}

export type FeedbackListener = (event: FeedbackEvent, spec: FeedbackSpec) => void;

/** Önemli bir olaydan sonra sıradan dokunuşların sustuğu süre. */
export const MASK_MS = 160;
/** Alışma: aynı ses bu pencere içinde tekrarlandıkça kısılır. */
export const HABITUATION_MS = 1500;
const HABITUATION_STEP = 0.7;
const HABITUATION_FLOOR = 0.25;

export interface FeedbackEngine {
  emit: (event: FeedbackEvent) => boolean;
  subscribe: (fn: FeedbackListener) => () => void;
  /** Son olaydan bu yana geçen süre (ms). */
  sinceLast: () => number;
}

export function createFeedbackEngine(out: FeedbackOutputs): FeedbackEngine {
  const listeners = new Set<FeedbackListener>();
  const lastByEvent = new Map<FeedbackEvent, number>();
  const repeats = new Map<FeedbackEvent, number>();
  let last = { at: -Infinity, priority: 0 };

  const guarded = (fn: () => void) => {
    try {
      fn();
    } catch (err) {
      console.warn("Geri bildirim kanalı çalışmadı", err);
    }
  };
  const at = (ms: number, fn: () => void) => (ms > 0 ? out.schedule(() => guarded(fn), ms) : guarded(fn));

  /** Ardışık tekrarda ses kısılır, sonra kendiliğinden toparlanır. */
  const gainFor = (event: FeedbackEvent, now: number) => {
    const prev = lastByEvent.get(event) ?? -Infinity;
    const count = now - prev < HABITUATION_MS ? (repeats.get(event) ?? 0) + 1 : 0;
    repeats.set(event, count);
    return Math.max(HABITUATION_FLOOR, HABITUATION_STEP ** count);
  };

  const emit = (event: FeedbackEvent): boolean => {
    const spec: FeedbackSpec = FEEDBACK[event];
    const now = out.now();
    if (now - (lastByEvent.get(event) ?? -Infinity) < spec.minGap) return false;
    if (now - last.at < MASK_MS && spec.priority < last.priority) return false;

    const gain = gainFor(event, now);
    lastByEvent.set(event, now);
    last = { at: now, priority: spec.priority };

    const { audio, haptic } = spec;
    if (haptic && out.hapticAllowed()) at(haptic.at, () => out.vibrate(haptic.cue));
    if (audio && out.soundAllowed()) at(audio.at, () => out.playSound(AUDIO[audio.cue], gain));
    listeners.forEach((fn) => guarded(() => fn(event, spec)));
    return true;
  };

  return {
    emit,
    subscribe: (fn) => {
      listeners.add(fn);
      return () => void listeners.delete(fn);
    },
    sinceLast: () => out.now() - last.at,
  };
}
