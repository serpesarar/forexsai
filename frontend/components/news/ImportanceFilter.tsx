"use client";

import { useNeuralLocale } from "@/components/neural/i18n";
import { Pills } from "@/components/ui/PageShell";
import { IMPORTANCE_LEVELS, type NewsImportance } from "@/lib/api/newsReactions";
import { IMPORTANCE } from "./newsImpactStyle";

const TEXT: Record<NewsImportance, [string, string]> = {
  critical: ["Yalnız çok önemliler", "Only the biggest"], high: ["Önemliler", "Important"], medium: ["Orta ve üstü", "Medium and up"], low: ["Hepsi", "Everything"],
};

export default function ImportanceFilter({ value, onChange }: { value: NewsImportance; onChange: (v: NewsImportance) => void }) {
  const { L } = useNeuralLocale();
  return (
    <Pills<NewsImportance> label={L("Ne kadar önemli?", "How important?")} value={value} onChange={onChange}
      options={IMPORTANCE_LEVELS.map((level) => ({ value: level, label: L(...TEXT[level]), hint: L(...IMPORTANCE[level].hint) }))} />
  );
}
