"use client";

/** Ses, titreşim, hareket ve maskot tercihleri. Bu cihazda saklanır, oturum gerektirmez. */
import type { ReactNode } from "react";
import { useNeuralLocale } from "@/components/neural/i18n";
import { Panel } from "@/components/ui/PageShell";
import { feedback } from "@/lib/feedback";
import { unlockAudio } from "@/lib/feedback/audio";
import { useFeedbackPreferences } from "@/lib/feedback/preferences";
import type { FeedbackEvent } from "@/lib/feedback/tokens";
import { useMobileStore } from "@/lib/mobile/mobileStore";
import { setHapticsAllowed } from "@/lib/mobile/nativeBridge";
import { Mascot } from "./Mascot";

const SAMPLES: { event: FeedbackEvent; label: [string, string] }[] = [
  { event: "select", label: ["Seçim", "Selection"] },
  { event: "open", label: ["Açma", "Open"] },
  { event: "close", label: ["Kapatma", "Close"] },
  { event: "success", label: ["Başarılı", "Success"] },
  { event: "warning", label: ["Uyarı", "Warning"] },
  { event: "error", label: ["Hata", "Error"] },
];

function Row({ title, hint, children }: { title: string; hint: string; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 px-5 py-4">
      <div className="min-w-0">
        <p className="text-sm font-medium text-ink">{title}</p>
        <p className="mt-0.5 text-[13px] text-ink-3">{hint}</p>
      </div>
      {children}
    </div>
  );
}

function Switch({ checked, label, onChange }: { checked: boolean; label: string; onChange: (v: boolean) => void }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      onClick={() => onChange(!checked)}
      className={`h-7 w-12 shrink-0 rounded-full p-0.5 transition-colors ${checked ? "bg-action" : "bg-white/[0.16]"}`}
    >
      <span className={`block h-6 w-6 rounded-full bg-white shadow ${checked ? "translate-x-5" : "translate-x-0"}`} />
    </button>
  );
}

function Samples() {
  const { L } = useNeuralLocale();
  return (
    <Panel className="flex flex-col items-center gap-5 p-6 sm:flex-row">
      <Mascot size={96} label={L("Fitil'e dokun", "Tap Fitil")} />
      <div className="flex-1">
        <p className="mb-3 text-center text-sm text-ink-2 sm:text-left">{L("Her olayın nasıl duyulup hissedildiğini deneyin.", "Try how each event sounds and feels.")}</p>
        <div className="flex flex-wrap justify-center gap-2 sm:justify-start">
          {SAMPLES.map((s) => (
            <button key={s.event} type="button" data-feedback={s.event} className="min-h-[44px] rounded-lg border border-white/[0.08] bg-raised px-4 text-sm text-ink">
              {L(...s.label)}
            </button>
          ))}
        </div>
      </div>
    </Panel>
  );
}

export function FeedbackSettings() {
  const { L } = useNeuralLocale();
  const { soundEnabled, volume, motion, mascotEnabled, update } = useFeedbackPreferences();
  const { hapticsEnabled, setHapticsEnabled } = useMobileStore();
  const setSound = (on: boolean) => {
    if (on) unlockAudio();
    update({ soundEnabled: on });
  };
  const setHaptics = (on: boolean) => {
    setHapticsAllowed(on);
    setHapticsEnabled(on);
  };
  return (
    <div className="space-y-4">
      <Samples />
      <Panel className="divide-y divide-white/[0.06]">
        <Row title={L("Arayüz sesleri", "Interface sounds")} hint={L("Kısa ve düşük sesli. Bildirim sessiz saatlerinde çalmaz.", "Short and quiet. Silent during notification quiet hours.")}>
          <Switch checked={soundEnabled} label={L("Arayüz sesleri", "Interface sounds")} onChange={setSound} />
        </Row>
        {soundEnabled && (
          <Row title={L("Ses düzeyi", "Volume")} hint={`%${Math.round(volume * 100)}`}>
            <input
              type="range" min={0.1} max={1} step={0.1} value={volume}
              aria-label={L("Ses düzeyi", "Volume")}
              onChange={(e) => {
                update({ volume: Number(e.target.value) });
                feedback.emit("select");
              }}
              className="fx-range h-11 w-40 cursor-pointer bg-transparent"
            />
          </Row>
        )}
        <Row title={L("Titreşim", "Haptics")} hint={L("Destekleyen telefonlarda çalışır.", "Works on phones that support it.")}>
          <Switch checked={hapticsEnabled} label={L("Titreşim", "Haptics")} onChange={setHaptics} />
        </Row>
        <Row title={L("Hareketi azalt", "Reduce motion")} hint={L("Kapalıyken cihazınızın hareket ayarı geçerlidir.", "When off, your device's motion setting applies.")}>
          <Switch checked={motion === "reduced"} label={L("Hareketi azalt", "Reduce motion")} onChange={(on) => update({ motion: on ? "reduced" : "system" })} />
        </Row>
        <Row title={L("Maskot", "Mascot")} hint={L("Fitil, boş ekranlarda ve asistanda görünür.", "Fitil appears on empty screens and in the assistant.")}>
          <Switch checked={mascotEnabled} label={L("Maskot", "Mascot")} onChange={(on) => update({ mascotEnabled: on })} />
        </Row>
      </Panel>
    </div>
  );
}
