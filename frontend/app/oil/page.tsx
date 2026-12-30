"use client";

import AuthGuard from "@/components/AuthGuard";
import { useNeuralLocale } from "@/components/neural/i18n";
import OilBalticPanel from "@/components/panels/OilBalticPanel";
import { PageShell } from "@/components/ui/PageShell";

export default function OilMapPage() {
  const { L } = useNeuralLocale();
  return (
    <AuthGuard>
      <PageShell title={L("Petrol nerede bekliyor?", "Where is the oil waiting?")}><OilBalticPanel /></PageShell>
    </AuthGuard>
  );
}
