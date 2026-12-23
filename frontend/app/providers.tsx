"use client";

import { MutationCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";

import { I18nProvider } from "../lib/i18n";
import { DashboardEditProvider } from "../contexts/DashboardEditContext";
import { WebSocketProvider } from "../contexts/WebSocketContext";
import { MobileAppShell } from "../components/mobile/MobileAppShell";
import { FeedbackProvider } from "../components/feedback/FeedbackProvider";
import { feedback } from "../lib/feedback";
import { startedByUser } from "../lib/feedback/gesture";
import { FEEDBACK, type FeedbackEvent } from "../lib/feedback/tokens";

/** Kaydet, sil, onayla gibi tüm işlemler sonucunu buradan duyurur. meta.feedback başarı olayını değiştirir. */
function createMutationCache() {
  return new MutationCache({
    onSuccess: (_data, _vars, _ctx, mutation) => {
      const event = mutation.meta?.feedback;
      if (!startedByUser(mutation.state.submittedAt)) return;
      feedback.emit(typeof event === "string" && event in FEEDBACK ? (event as FeedbackEvent) : "success");
    },
    onError: (_err, _vars, _ctx, mutation) => {
      if (startedByUser(mutation.state.submittedAt)) feedback.emit("error");
    },
  });
}

export default function Providers({ children }: { children: React.ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        mutationCache: createMutationCache(),
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            gcTime: 10 * 60_000,
            // 2026-08-26: ikisi de `false` idi. Sonuç: bir panel bir kez
            // yüklendikten sonra HİÇBİR ŞEY yeniden çekmiyordu — sekmeye geri
            // dönmek, ağın kopup gelmesi, hiçbiri tetiklemiyordu. Kullanıcı
            // günlerce eski veriye bakıyordu (Evrim Paneli'ndeki decider
            // geçmişi vakası). staleTime zaten gereksiz isteği önlüyor;
            // odak/yeniden-bağlanma tetiklerinin kapalı olması için sebep yok.
            refetchOnWindowFocus: true,
            refetchOnReconnect: true,
            retry: 1,
            retryDelay: 3000,
          },
        },
      })
  );

  return (
    <I18nProvider>
      <QueryClientProvider client={client}>
        <WebSocketProvider>
          <DashboardEditProvider>
            <FeedbackProvider>
              <MobileAppShell>{children}</MobileAppShell>
            </FeedbackProvider>
          </DashboardEditProvider>
        </WebSocketProvider>
      </QueryClientProvider>
    </I18nProvider>
  );
}
