"use client";

import { AudioLines } from "lucide-react";
import { FeedbackSettings } from "@/components/feedback/FeedbackSettings";
import { useNeuralLocale } from "@/components/neural/i18n";
import { PageShell } from "@/components/ui/PageShell";

export default function FeedbackPage() {
  const { L } = useNeuralLocale();
  return (
    <PageShell icon={AudioLines} title={L("Ses, titreşim ve hareket", "Sound, haptics and motion")} subtitle={L("Tercihler bu cihazda saklanır.", "Preferences are saved on this device.")}>
      <div className="max-w-2xl"><FeedbackSettings /></div>
    </PageShell>
  );
}
