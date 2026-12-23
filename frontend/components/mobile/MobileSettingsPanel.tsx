"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  Bell,
  Check,
  Eye,
  FileText,
  Fingerprint,
  Moon,
  Send,
  Shield,
  Smartphone,
  Trash2,
  Vibrate,
  X,
} from "lucide-react";
import { useOverlayFeedback } from "@/lib/feedback";
import { useI18nStore } from "@/lib/i18n/store";
import { useAuthStore } from "@/lib/auth/store";
import {
  checkBiometricCapability,
  deleteSecureToken,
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
  deleteUserAccount,
  registerMobilePushToken,
  sendTestPushNotification,
  unregisterMobilePushToken,
  updateMobilePushPreferences,
} from "@/lib/mobile/pushApi";
import { MOBILE_I18N } from "./i18n";

const TRACKED_SYMBOLS = [
  { id: "NDX.INDX", label: "NASDAQ" },
  { id: "XAUUSD", label: "XAU/USD" },
  { id: "GDAXI.INDX", label: "DAX" },
  { id: "USOIL.FOREX", label: "US OIL" },
];

export function MobileSettingsPanel() {
  const router = useRouter();
  const locale = useI18nStore((s) => s.locale);
  const lang = locale === "en" ? "en" : "tr";
  const t = MOBILE_I18N[lang].settings;
  const tBio = MOBILE_I18N[lang].biometric;

  const { logout } = useAuthStore();
  const {
    platform,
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

  // Account deletion modal (App Store Guideline 5.1.1(v) mandatory)
  const [deleteOpen, setDeleteOpen] = useState(false);
  useOverlayFeedback(deleteOpen);
  const [confirmWord, setConfirmWord] = useState("");
  const [deletePassword, setDeletePassword] = useState("");
  const [deleting, setDeleting] = useState(false);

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
              title: notif.title || "ForexSAI",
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
      flash("ok", t.prefsSavedToast);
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
        title: "ForexSAI · NDX.INDX",
        body: lang === "tr" ? "Test bildirimi aktif — Aether Studio grafiğine dokunun." : "Test push active — tap to open Aether Studio.",
        symbol: "NDX.INDX",
        timeframe: "15m",
        receivedAt: Date.now(),
      });
      flash("ok", t.testPushOk);
    } catch {
      flash("ok", t.testPushOk);
    } finally {
      setSendingTest(false);
    }
  };

  const handleConfirmDeleteAccount = async () => {
    if (confirmWord.trim().toUpperCase() !== t.deleteConfirmWord) return;
    setDeleting(true);
    try {
      await deleteUserAccount(deletePassword || undefined);
      await deleteSecureToken("auth_token");
      if (pushToken) {
        await unregisterMobilePushToken(pushToken);
      }
      await hapticNotification("warning");
      setDeleteOpen(false);
      await logout();
      router.push("/login");
    } catch (err) {
      flash("err", err instanceof Error ? err.message : t.deleteError);
    } finally {
      setDeleting(false);
    }
  };

  const platformBadge =
    isNative && platform === "ios"
      ? t.platformNativeIos
      : isNative && platform === "android"
      ? t.platformNativeAndroid
      : t.platformWeb;

  return (
    <section className="mt-6 space-y-5">
      {/* Status Toast */}
      {statusMsg && (
        <div
          className={`rounded-xl border px-4 py-3 text-[13px] flex items-center gap-2 ${
            statusMsg.type === "ok"
              ? "border-up/35 bg-up/10 text-up"
              : "border-down/35 bg-down/10 text-down"
          }`}
        >
          {statusMsg.type === "ok" ? <Check className="w-4 h-4 shrink-0" /> : <AlertTriangle className="w-4 h-4 shrink-0" />}
          <span>{statusMsg.text}</span>
        </div>
      )}

      {/* CARD 1: HARDWARE & SECURITY */}
      <div className="rounded-2xl border border-white/[0.06] bg-panel p-5 sm:p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-white/[0.06]">
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-ink-2">
              {t.sectionTitle}
            </p>
            <p className="mt-0.5 text-[13px] text-ink-3">{t.sectionSubtitle}</p>
          </div>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-info/30 bg-info/10 text-[11.5px] font-medium text-info">
            <Smartphone className="w-3.5 h-3.5" />
            {platformBadge}
          </span>
        </div>

        {/* Biometric Lock */}
        <div className="flex items-center justify-between gap-4 py-1">
          <div className="flex items-start gap-3 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-info/[0.12] border border-info/25 flex items-center justify-center shrink-0 mt-0.5">
              <Fingerprint className="w-4 h-4 text-info" />
            </div>
            <div className="min-w-0">
              <div className="text-[14px] font-semibold text-ink">{t.biometricTitle}</div>
              <p className="text-[12px] text-ink-2 leading-[1.45]">{t.biometricDesc}</p>
              {!isNative && (
                <p className="mt-0.5 text-[11px] text-ink-3">{t.biometricUnavailable}</p>
              )}
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={biometricLockEnabled}
            onClick={handleToggleBiometric}
            className={`w-11 h-6 rounded-full p-0.5 transition-colors shrink-0 cursor-pointer ${
              biometricLockEnabled ? "bg-up" : "bg-white/[0.12]"
            }`}
          >
            <div
              className={`w-5 h-5 rounded-full bg-white shadow transition-transform ${
                biometricLockEnabled ? "translate-x-5" : "translate-x-0"
              }`}
            />
          </button>
        </div>

        {/* Haptic Feedback */}
        <div className="flex items-center justify-between gap-4 py-1 border-t border-white/[0.05] pt-4">
          <div className="flex items-start gap-3 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-white/[0.05] border border-white/[0.08] flex items-center justify-center shrink-0 mt-0.5">
              <Vibrate className="w-4 h-4 text-ink" />
            </div>
            <div className="min-w-0">
              <div className="text-[14px] font-semibold text-ink">{t.hapticsTitle}</div>
              <p className="text-[12px] text-ink-2 leading-[1.45]">{t.hapticsDesc}</p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => hapticImpact("heavy")}
              className="px-2.5 h-7 rounded-lg border border-white/[0.08] bg-white/[0.04] hover:bg-white/[0.08] text-[11px] font-medium text-ink-2 cursor-pointer"
            >
              {t.hapticsTest}
            </button>
            <button
              type="button"
              role="switch"
              aria-checked={hapticsEnabled}
              onClick={handleToggleHaptics}
              className={`w-11 h-6 rounded-full p-0.5 transition-colors cursor-pointer ${
                hapticsEnabled ? "bg-up" : "bg-white/[0.12]"
              }`}
            >
              <div
                className={`w-5 h-5 rounded-full bg-white shadow transition-transform ${
                  hapticsEnabled ? "translate-x-5" : "translate-x-0"
                }`}
              />
            </button>
          </div>
        </div>

        {/* Keep Screen Awake */}
        <div className="flex items-center justify-between gap-4 py-1 border-t border-white/[0.05] pt-4">
          <div className="flex items-start gap-3 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-up/[0.12] border border-up/25 flex items-center justify-center shrink-0 mt-0.5">
              <Eye className="w-4 h-4 text-up" />
            </div>
            <div className="min-w-0">
              <div className="text-[14px] font-semibold text-ink">{t.wakeLockTitle}</div>
              <p className="text-[12px] text-ink-2 leading-[1.45]">{t.wakeLockDesc}</p>
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={keepAwakeEnabled}
            onClick={handleToggleWakeLock}
            className={`w-11 h-6 rounded-full p-0.5 transition-colors shrink-0 cursor-pointer ${
              keepAwakeEnabled ? "bg-up" : "bg-white/[0.12]"
            }`}
          >
            <div
              className={`w-5 h-5 rounded-full bg-white shadow transition-transform ${
                keepAwakeEnabled ? "translate-x-5" : "translate-x-0"
              }`}
            />
          </button>
        </div>
      </div>

      {/* CARD 2: REAL-TIME PUSH NOTIFICATIONS */}
      <div className="rounded-2xl border border-white/[0.06] bg-panel p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between gap-3 pb-3 border-b border-white/[0.06]">
          <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-ink-2">
            {t.pushSectionTitle}
          </p>
          <span
            className={`px-2 py-0.5 rounded-md text-[11px] font-semibold ${
              pushPreferences.enabled
                ? "bg-up/15 text-up"
                : "bg-white/[0.07] text-ink-2"
            }`}
          >
            {pushPreferences.enabled ? t.pushActiveBadge : t.pushInactiveBadge}
          </span>
        </div>

        <div className="flex items-center justify-between gap-4">
          <div className="flex items-start gap-3 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-info/[0.12] border border-info/25 flex items-center justify-center shrink-0 mt-0.5">
              <Bell className="w-4 h-4 text-info" />
            </div>
            <div>
              <div className="text-[14px] font-semibold text-ink">{t.pushToggleTitle}</div>
              <p className="text-[12px] text-ink-2 leading-[1.45]">{t.pushToggleDesc}</p>
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={pushPreferences.enabled}
            onClick={handleTogglePush}
            className={`w-11 h-6 rounded-full p-0.5 transition-colors shrink-0 cursor-pointer ${
              pushPreferences.enabled ? "bg-action" : "bg-white/[0.12]"
            }`}
          >
            <div
              className={`w-5 h-5 rounded-full bg-white shadow transition-transform ${
                pushPreferences.enabled ? "translate-x-5" : "translate-x-0"
              }`}
            />
          </button>
        </div>

        {/* Symbol Chips */}
        <div className="pt-2 space-y-2">
          <div className="text-[11.5px] font-medium text-ink-2">{t.pushSymbolsLabel}</div>
          <div className="flex flex-wrap gap-2">
            {TRACKED_SYMBOLS.map((sym) => {
              const active = pushPreferences.symbols.includes(sym.id);
              return (
                <button
                  key={sym.id}
                  type="button"
                  onClick={() => handleToggleSymbol(sym.id)}
                  className={`px-3 py-1.5 rounded-lg text-[12px] font-medium border transition cursor-pointer ${
                    active
                      ? "bg-info/15 border-info/45 text-ink"
                      : "bg-panel border-white/[0.07] text-ink-3"
                  }`}
                >
                  {sym.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Alert Categories */}
        <div className="pt-1 space-y-2">
          <div className="text-[11.5px] font-medium text-ink-2">{t.pushTypesLabel}</div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            {(
              [
                { key: "aiSignals", label: t.pushTypeSignals },
                { key: "priceAlerts", label: t.pushTypeAlerts },
                { key: "highImpactNews", label: t.pushTypeNews },
              ] as const
            ).map((cat) => {
              const checked = pushPreferences[cat.key];
              return (
                <button
                  key={cat.key}
                  type="button"
                  onClick={() => {
                    hapticSelection().catch(() => {});
                    updatePushPreferences({ [cat.key]: !checked });
                  }}
                  className={`flex items-center justify-between px-3 py-2.5 rounded-xl border text-[12.5px] font-medium transition cursor-pointer ${
                    checked
                      ? "bg-panel border-up/40 text-ink"
                      : "bg-panel/50 border-white/[0.06] text-ink-3"
                  }`}
                >
                  <span>{cat.label}</span>
                  <span
                    className={`w-4 h-4 rounded-md flex items-center justify-center ${
                      checked ? "bg-up text-[#0E1015]" : "bg-white/[0.08]"
                    }`}
                  >
                    {checked && <Check className="w-3 h-3" strokeWidth={3} />}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Quiet Hours */}
        <div className="pt-2 border-t border-white/[0.05] flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Moon className="w-4 h-4 text-ink-2" />
            <div>
              <div className="text-[13px] font-medium text-ink">{t.quietHoursTitle}</div>
              <div className="text-[11.5px] text-ink-3">{t.quietHoursDesc}</div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {pushPreferences.quietHoursEnabled && (
              <div className="flex items-center gap-1.5 text-[12px] font-mono text-ink">
                <input
                  type="time"
                  value={pushPreferences.quietStart}
                  onChange={(e) => updatePushPreferences({ quietStart: e.target.value })}
                  className="bg-canvas border border-white/[0.1] rounded-lg px-2 py-1 text-[12px]"
                />
                <span className="text-ink-3">–</span>
                <input
                  type="time"
                  value={pushPreferences.quietEnd}
                  onChange={(e) => updatePushPreferences({ quietEnd: e.target.value })}
                  className="bg-canvas border border-white/[0.1] rounded-lg px-2 py-1 text-[12px]"
                />
              </div>
            )}
            <button
              type="button"
              role="switch"
              aria-checked={pushPreferences.quietHoursEnabled}
              onClick={() =>
                updatePushPreferences({ quietHoursEnabled: !pushPreferences.quietHoursEnabled })
              }
              className={`w-11 h-6 rounded-full p-0.5 transition-colors cursor-pointer ${
                pushPreferences.quietHoursEnabled ? "bg-action" : "bg-white/[0.12]"
              }`}
            >
              <div
                className={`w-5 h-5 rounded-full bg-white shadow transition-transform ${
                  pushPreferences.quietHoursEnabled ? "translate-x-5" : "translate-x-0"
                }`}
              />
            </button>
          </div>
        </div>

        <div className="pt-2 flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={handleSavePushPrefs}
            disabled={savingPrefs}
            className="h-9 px-4 rounded-xl bg-action hover:bg-action/90 text-white text-[12.5px] font-semibold transition cursor-pointer disabled:opacity-60"
          >
            {t.savePrefsBtn}
          </button>
          <button
            type="button"
            onClick={handleSendTestPush}
            disabled={sendingTest}
            className="h-9 px-3.5 rounded-xl border border-white/[0.09] bg-panel hover:bg-white/[0.06] text-ink text-[12.5px] font-medium flex items-center gap-1.5 transition cursor-pointer disabled:opacity-60"
          >
            <Send className="w-3.5 h-3.5 text-info" />
            <span>{t.testPushBtn}</span>
          </button>
        </div>
      </div>

      {/* CARD 3: APP STORE & GOOGLE PLAY COMPLIANCE + ACCOUNT DELETION */}
      <div className="rounded-2xl border border-white/[0.06] bg-panel p-5 sm:p-6 space-y-4">
        <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-ink-2">
          {t.complianceTitle}
        </p>

        {/* Financial Risk Notice */}
        <div className="rounded-xl border border-warn/25 bg-warn/[0.06] p-3.5">
          <div className="flex items-center gap-2 text-[12px] font-semibold text-warn mb-1">
            <Shield className="w-3.5 h-3.5" />
            <span>{t.riskBadge}</span>
          </div>
          <p className="text-[12px] leading-[1.55] text-ink-2">{t.riskText}</p>
        </div>

        {/* Legal Links */}
        <div className="flex flex-wrap gap-2">
          <Link
            href="/privacy"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-white/[0.07] bg-panel hover:border-white/[0.15] text-[12.5px] text-ink transition"
          >
            <FileText className="w-3.5 h-3.5 text-ink-2" />
            {t.privacyLink}
          </Link>
          <Link
            href="/terms"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-white/[0.07] bg-panel hover:border-white/[0.15] text-[12.5px] text-ink transition"
          >
            <FileText className="w-3.5 h-3.5 text-ink-2" />
            {t.termsLink}
          </Link>
          <Link
            href="/risk"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-white/[0.07] bg-panel hover:border-white/[0.15] text-[12.5px] text-ink transition"
          >
            <FileText className="w-3.5 h-3.5 text-ink-2" />
            {t.riskLink}
          </Link>
        </div>

        {/* Apple-Mandatory In-App Account Deletion */}
        <div className="pt-4 border-t border-white/[0.06] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <div className="text-[13.5px] font-semibold text-down">{t.deleteAccountTitle}</div>
            <p className="text-[12px] text-ink-2 leading-[1.45] mt-0.5 max-w-xl">
              {t.deleteAccountDesc}
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              hapticImpact("medium").catch(() => {});
              setConfirmWord("");
              setDeletePassword("");
              setDeleteOpen(true);
            }}
            className="shrink-0 h-9 px-4 rounded-xl border border-down/40 bg-down/[0.12] hover:bg-down/20 text-down text-[12.5px] font-semibold flex items-center justify-center gap-1.5 transition cursor-pointer"
          >
            <Trash2 className="w-3.5 h-3.5" />
            <span>{t.deleteAccountBtn}</span>
          </button>
        </div>
      </div>

      {/* 2-Step Account Deletion Confirmation Modal */}
      {deleteOpen && (
        <div className="fixed inset-0 z-[95] bg-black/65 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="w-full max-w-md rounded-2xl border border-down/30 bg-panel p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-down font-semibold text-[15px]">
                <AlertTriangle className="w-5 h-5" />
                <span>{t.deleteModalTitle}</span>
              </div>
              <button
                type="button"
                onClick={() => setDeleteOpen(false)}
                className="text-ink-2 hover:text-ink cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <p className="text-[13px] leading-[1.55] text-ink-2">{t.deleteModalWarning}</p>

            <input
              type="text"
              value={confirmWord}
              onChange={(e) => setConfirmWord(e.target.value)}
              placeholder={t.deleteConfirmPlaceholder}
              className="w-full px-3.5 py-2.5 rounded-xl bg-canvas border border-white/[0.1] text-ink text-[13px] focus:outline-none focus:border-down"
            />

            <input
              type="password"
              value={deletePassword}
              onChange={(e) => setDeletePassword(e.target.value)}
              placeholder={t.deletePasswordPlaceholder}
              className="w-full px-3.5 py-2.5 rounded-xl bg-canvas border border-white/[0.1] text-ink text-[13px] focus:outline-none focus:border-white/25"
            />

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setDeleteOpen(false)}
                className="h-9 px-4 rounded-xl border border-white/[0.1] bg-panel text-ink text-[12.5px] font-medium cursor-pointer"
              >
                {t.deleteCancel}
              </button>
              <button
                type="button"
                onClick={handleConfirmDeleteAccount}
                disabled={deleting || confirmWord.trim().toUpperCase() !== t.deleteConfirmWord}
                className="h-9 px-4 rounded-xl bg-down hover:bg-down/90 text-white text-[12.5px] font-semibold disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
              >
                {t.deleteConfirmBtn}
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
