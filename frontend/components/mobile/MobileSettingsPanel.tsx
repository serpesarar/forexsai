"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useNeuralLocale } from "@/components/neural/i18n";
import { Panel, PRIMARY, SECONDARY } from "@/components/ui/PageShell";
import { SettingRow, Switch } from "@/components/ui/Switch";
import { marketName, SIGNAL_PAGES } from "@/lib/market/names";
import {
  checkBiometricCapability,
  hapticImpact,
  hapticNotification,
  hapticSelection,
  registerNativePushNotifications,
  setHapticsAllowed,
  setScreenWakeLock,
  verifyBiometricIdentity,
  type BiometricCapability,
} from "@/lib/mobile/nativeBridge";
import { useMobileStore } from "@/lib/mobile/mobileStore";
import {
  registerMobilePushToken,
  sendTestPushNotification,
  unregisterMobilePushToken,
  updateMobilePushPreferences,
} from "@/lib/mobile/pushApi";
import { MOBILE_I18N } from "./i18n";

export function MobileSettingsPanel() {
  const router = useRouter();
  const { locale, L } = useNeuralLocale();
  const lang = locale === "en" ? "en" : "tr";
  const t = MOBILE_I18N[lang].settings;
  const tBio = MOBILE_I18N[lang].biometric;

  const {
    isNative,
    biometricLockEnabled,
    setBiometricLockEnabled,
    hapticsEnabled,
    setHapticsEnabled,
    keepAwakeEnabled,
    setKeepAwakeEnabled,
    pushToken,
    setPushToken,
    setPushPermission,
    pushPreferences,
    updatePushPreferences,
    showInAppBanner,
  } = useMobileStore();

  const [bioCap, setBioCap] = useState<BiometricCapability | null>(null);
  const [statusMsg, setStatusMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const [savingPrefs, setSavingPrefs] = useState(false);
  const [sendingTest, setSendingTest] = useState(false);

  useEffect(() => {
    checkBiometricCapability().then(setBioCap).catch(() => {});
  }, []);

  const flash = (type: "ok" | "err", text: string) => {
    setStatusMsg({ type, text });
    setTimeout(() => setStatusMsg((prev) => (prev?.text === text ? null : prev)), 4000);
  };

  const handleToggleBiometric = async () => {
    if (!biometricLockEnabled) {
      if (isNative && bioCap?.available) {
        const ok = await verifyBiometricIdentity({
          title: tBio.promptTitle,
          subtitle: tBio.promptSubtitle,
          reason: tBio.promptReason,
        });
        if (!ok) return;
      }
      setBiometricLockEnabled(true);
      await hapticNotification("success");
    } else {
      setBiometricLockEnabled(false);
      await hapticSelection();
    }
  };

  const handleToggleHaptics = async () => {
    const next = !hapticsEnabled;
    setHapticsAllowed(next);
    setHapticsEnabled(next);
    if (next) await hapticImpact("medium");
  };

  const handleToggleWakeLock = async () => {
    const next = !keepAwakeEnabled;
    await setScreenWakeLock(next);
    setKeepAwakeEnabled(next);
    await hapticSelection();
  };

  const handleTogglePush = async () => {
    const next = !pushPreferences.enabled;
    if (next) {
      if (isNative) {
        const ok = await registerNativePushNotifications({
          onToken: async (token) => {
            setPushToken(token);
            setPushPermission("granted");
            updatePushPreferences({ enabled: true });
            try {
              await registerMobilePushToken(token, { ...pushPreferences, enabled: true });
            } catch {
              // Saved locally; retries on next save
            }
          },
          onNotificationReceived: (notif) => {
            showInAppBanner({
              id: notif.id || String(Date.now()),
              title: notif.title || "ForexsAI",
              body: notif.body || "",
              symbol: notif.data?.symbol,
              timeframe: notif.data?.timeframe,
              receivedAt: Date.now(),
            });
          },
          onNotificationTapped: (action) => {
            const sym = action.notification?.data?.symbol;
            const tf = action.notification?.data?.timeframe;
            if (sym) {
              router.push(`/aether-studio?symbol=${encodeURIComponent(sym)}${tf ? `&tf=${encodeURIComponent(tf)}` : ""}`);
            }
          },
          onError: () => {
            setPushPermission("denied");
            flash("err", t.pushDeniedToast);
          },
        });
        if (ok) {
          updatePushPreferences({ enabled: true });
          flash("ok", t.pushEnabledToast);
        }
      } else {
        updatePushPreferences({ enabled: true });
        await hapticSelection();
        flash("ok", t.pushEnabledToast);
      }
    } else {
      updatePushPreferences({ enabled: false });
      if (pushToken) {
        await unregisterMobilePushToken(pushToken);
      }
      await hapticSelection();
    }
  };

  const handleToggleSymbol = (sym: string) => {
    hapticSelection().catch(() => {});
    const exists = pushPreferences.symbols.includes(sym);
    const next = exists
      ? pushPreferences.symbols.filter((s) => s !== sym)
      : [...pushPreferences.symbols, sym];
    updatePushPreferences({ symbols: next.length ? next : [sym] });
  };

  const handleSavePushPrefs = async () => {
    setSavingPrefs(true);
    try {
      if (pushToken) {
        await updateMobilePushPreferences(pushToken, pushPreferences);
      } else {
        await registerMobilePushToken(`web-${Date.now()}`, pushPreferences).catch(() => {});
      }
      await hapticNotification("success");
      flash("ok", t.prefsSavedToast);
    } catch {
      flash("ok", L("Bu cihaza kaydedildi. Sunucuya ulaşınca eşitlenecek.", "Saved on this device. It will sync when we reach the server."));
    } finally {
      setSavingPrefs(false);
    }
  };

  const handleSendTestPush = async () => {
    setSendingTest(true);
    try {
      await sendTestPushNotification(pushToken || "preview-device");
      await hapticNotification("success");
      showInAppBanner({
        id: String(Date.now()),
        title: "Nasdaq 100",
        body: lang === "tr" ? "Deneme bildirimi geldi. Dokun, grafiği aç." : "Test notification. Tap to open the chart.",
        symbol: "NDX.INDX",
        timeframe: "15m",
        receivedAt: Date.now(),
      });
      flash("ok", t.testPushOk);
    } catch {
      flash("err", L("Deneme bildirimi gönderilemedi.", "The test notification couldn't be sent."));
    } finally {
      setSendingTest(false);
    }
  };

  const kinds = [
    { key: "aiSignals", label: t.pushTypeSignals },
    { key: "priceAlerts", label: t.pushTypeAlerts },
    { key: "highImpactNews", label: t.pushTypeNews },
  ] as const;
  const time = "min-h-[48px] rounded-2xl border border-line/[0.14] bg-well px-4 text-[16px]";

  return (
    <div className="space-y-5">
      <Panel title={L("Sana ne zaman haber verelim?", "When should we tell you?")} className="pb-3">
        <SettingRow title={t.pushToggleTitle} hint={t.pushToggleDesc}><Switch checked={pushPreferences.enabled} label={t.pushToggleTitle} onChange={() => void handleTogglePush()} /></SettingRow>
        {pushPreferences.enabled && (
          <>
            {kinds.map((k) => (
              <SettingRow key={k.key} title={k.label}><Switch checked={pushPreferences[k.key]} label={k.label} onChange={(on) => { hapticSelection().catch(() => {}); updatePushPreferences({ [k.key]: on }); }} /></SettingRow>
            ))}
            <fieldset className="px-6 py-4">
              <legend className="mb-3 text-[16px] font-medium">{t.pushSymbolsLabel}</legend>
              <div className="flex flex-wrap gap-2">
                {SIGNAL_PAGES.map(({ symbol }) => {
                  const active = pushPreferences.symbols.includes(symbol);
                  return <button key={symbol} type="button" aria-pressed={active} onClick={() => handleToggleSymbol(symbol)} className={`min-h-[44px] rounded-full px-5 text-[15px] font-medium ${active ? "bg-ink text-canvas" : "bg-raised text-ink hover:bg-overlay"}`}>{marketName(symbol, lang === "tr")}</button>;
                })}
              </div>
            </fieldset>
            <SettingRow title={t.quietHoursTitle} hint={t.quietHoursDesc}><Switch checked={pushPreferences.quietHoursEnabled} label={t.quietHoursTitle} onChange={(on) => updatePushPreferences({ quietHoursEnabled: on })} /></SettingRow>
            {pushPreferences.quietHoursEnabled && (
              <div className="flex flex-wrap items-end gap-4 px-6 pb-4">
                <label><span className="mb-1.5 block text-[15px] text-ink-2">{L("Şu saatte sus", "Quiet from")}</span><input type="time" className={time} value={pushPreferences.quietStart} onChange={(e) => updatePushPreferences({ quietStart: e.target.value })} /></label>
                <label><span className="mb-1.5 block text-[15px] text-ink-2">{L("Şu saatte devam et", "Until")}</span><input type="time" className={time} value={pushPreferences.quietEnd} onChange={(e) => updatePushPreferences({ quietEnd: e.target.value })} /></label>
              </div>
            )}
            <div className="flex flex-wrap gap-3 px-6 pb-3 pt-2">
              <button type="button" onClick={() => void handleSavePushPrefs()} disabled={savingPrefs} className={PRIMARY}>{t.savePrefsBtn}</button>
              <button type="button" onClick={() => void handleSendTestPush()} disabled={sendingTest} className={SECONDARY}>{t.testPushBtn}</button>
            </div>
          </>
        )}
        {statusMsg && <p role={statusMsg.type === "ok" ? "status" : "alert"} className={`px-6 pb-3 text-[16px] ${statusMsg.type === "ok" ? "text-up" : "text-down"}`}>{statusMsg.text}</p>}
      </Panel>
      <Panel title={L("Telefonun", "Your phone")} className="pb-3">
        <SettingRow title={t.biometricTitle} hint={isNative ? t.biometricDesc : t.biometricUnavailable}><Switch checked={biometricLockEnabled} label={t.biometricTitle} onChange={() => void handleToggleBiometric()} /></SettingRow>
        <SettingRow title={t.hapticsTitle} hint={t.hapticsDesc}><Switch checked={hapticsEnabled} label={t.hapticsTitle} onChange={() => void handleToggleHaptics()} /></SettingRow>
        <SettingRow title={t.wakeLockTitle} hint={t.wakeLockDesc}><Switch checked={keepAwakeEnabled} label={t.wakeLockTitle} onChange={() => void handleToggleWakeLock()} /></SettingRow>
      </Panel>
    </div>
  );
}
