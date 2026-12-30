"use client";

import AuthGuard from "@/components/AuthGuard";
import { MobileSettingsPanel } from "@/components/mobile/MobileSettingsPanel";
import { useNeuralLocale } from "@/components/neural/i18n";
import { PageShell } from "@/components/ui/PageShell";

export default function NotificationsPage() {
  const { L } = useNeuralLocale();
  return (
    <AuthGuard>
      <PageShell narrow back={{ href: "/account", label: L("Hesabın", "Your account") }} title={L("Bildirimler ve telefon", "Notifications and phone")}
        subtitle={L("Ne zaman haber verelim, ne zaman susalım?", "When should we tell you, and when should we stay quiet?")}>
        <MobileSettingsPanel />
      </PageShell>
    </AuthGuard>
  );
}
