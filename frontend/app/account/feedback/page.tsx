"use client";

import { FeedbackSettings } from "@/components/feedback/FeedbackSettings";
import { useNeuralLocale } from "@/components/neural/i18n";
import { PageShell } from "@/components/ui/PageShell";

export default function FeedbackPage() {
  const { L } = useNeuralLocale();
  return (
    <PageShell back={{ href: "/account", label: L("Hesabın", "Your account") }} narrow title={L("Ses, titreşim ve hareket", "Sound, haptics and motion")} subtitle={L("Tercihler bu cihazda saklanır.", "Preferences are saved on this device.")}>
      <FeedbackSettings />
    </PageShell>
  );
}
