"use client";

import { Eye, EyeOff } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import AuthGuard from "@/components/AuthGuard";
import { useNeuralLocale } from "@/components/neural/i18n";
import { FIELD, PageShell, Panel, PRIMARY, SECONDARY } from "@/components/ui/PageShell";
import { accountRequest, useAccountError } from "@/lib/auth/accountApi";
import { useAuthStore } from "@/lib/auth/store";
import { useMobileStore } from "@/lib/mobile/mobileStore";
import { deleteSecureToken } from "@/lib/mobile/nativeBridge";
import { unregisterMobilePushToken } from "@/lib/mobile/pushApi";

/** Sunucudaki alt sınır: auth_service.MIN_PASSWORD_LENGTH. */
const MIN_PASSWORD = 8;

function PasswordInput({ label, value, onChange, autoComplete, hint }: { label: string; value: string; onChange: (v: string) => void; autoComplete: string; hint?: string }) {
  const { L } = useNeuralLocale();
  const [visible, setVisible] = useState(false);
  return (
    <div>
      <label>
        <span className="mb-1.5 block text-[15px] text-ink-2">{label}</span>
        <span className="relative block">
          <input required type={visible ? "text" : "password"} autoComplete={autoComplete} value={value} onChange={(e) => onChange(e.target.value)} className={`${FIELD} !pr-14`} />
          <button type="button" onClick={() => setVisible(!visible)} aria-label={visible ? L("Şifreyi gizle", "Hide password") : L("Şifreyi göster", "Show password")} aria-pressed={visible} className="absolute right-1 top-1 flex h-11 w-11 items-center justify-center rounded-full text-ink-2 hover:text-ink">
            {visible ? <EyeOff size={20} aria-hidden /> : <Eye size={20} aria-hidden />}
          </button>
        </span>
      </label>
      {hint && <p className="mt-1.5 text-[15px] text-ink-2">{hint}</p>}
    </div>
  );
}

function ChangePassword() {
  const { L } = useNeuralLocale();
  const explain = useAccountError();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(null);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (next.length < MIN_PASSWORD) return setResult({ ok: false, text: L(`Yeni şifre en az ${MIN_PASSWORD} karakter olmalı.`, `The new password needs at least ${MIN_PASSWORD} characters.`) });
    setBusy(true);
    setResult(null);
    try {
      await accountRequest("/api/auth/change-password", "POST", { current_password: current, new_password: next });
      setCurrent("");
      setNext("");
      setResult({ ok: true, text: L("Şifren değişti.", "Your password has been changed.") });
    } catch (err) {
      setResult({ ok: false, text: explain(err) });
    } finally {
      setBusy(false);
    }
  };
  return (
    <Panel title={L("Şifreni değiştir", "Change your password")}>
      <form onSubmit={(e) => void submit(e)} className="space-y-5 p-6 pt-4">
        <PasswordInput label={L("Şimdiki şifren", "Current password")} value={current} onChange={setCurrent} autoComplete="current-password" />
        <PasswordInput label={L("Yeni şifren", "New password")} value={next} onChange={setNext} autoComplete="new-password" hint={L(`En az ${MIN_PASSWORD} karakter. Göz simgesiyle kontrol edebilirsin.`, `At least ${MIN_PASSWORD} characters. Use the eye to check it.`)} />
        {result && <p role={result.ok ? "status" : "alert"} className={`text-[16px] ${result.ok ? "text-up" : "text-down"}`}>{result.text}</p>}
        <button type="submit" disabled={busy || !current || !next} className={PRIMARY}>{busy ? L("Değişiyor…", "Changing…") : L("Şifreyi değiştir", "Change password")}</button>
      </form>
    </Panel>
  );
}

/** App Store 5.1.1(v): hesap uygulama içinden silinebilmeli. */
function DeleteAccount() {
  const { L } = useNeuralLocale();
  const router = useRouter();
  const explain = useAccountError();
  const logout = useAuthStore((s) => s.logout);
  const pushToken = useMobileStore((s) => s.pushToken);
  const [open, setOpen] = useState(false);
  const [word, setWord] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const expected = L("SİL", "DELETE");
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await accountRequest("/api/auth/account", "DELETE", { confirm: true, password });
      await deleteSecureToken("auth_token");
      if (pushToken) await unregisterMobilePushToken(pushToken);
      await logout();
      router.push("/");
    } catch (err) {
      setError(explain(err));
      setBusy(false);
    }
  };
  return (
    <Panel title={L("Hesabını sil", "Delete your account")} note={L("Profilin, alarmların ve oturumların kalıcı olarak silinir. Geri getiremeyiz.", "Your profile, alerts and sessions are deleted for good. We can't bring them back.")}>
      <div className="p-6 pt-4">
        {!open ? <button type="button" onClick={() => setOpen(true)} className={`${SECONDARY} !text-down`}>{L("Hesabımı silmek istiyorum", "I want to delete my account")}</button> : (
          <form onSubmit={(e) => void submit(e)} className="space-y-5">
            <label className="block"><span className="mb-1.5 block text-[15px] text-ink-2">{L(`Emin olmak için ${expected} yaz`, `Type ${expected} to confirm`)}</span><input autoFocus autoComplete="off" className={FIELD} value={word} onChange={(e) => setWord(e.target.value)} /></label>
            <PasswordInput label={L("Şifren", "Your password")} value={password} onChange={setPassword} autoComplete="current-password" />
            {error && <p role="alert" className="text-[16px] text-down">{error}</p>}
            <div className="flex flex-wrap gap-3">
              <button type="button" onClick={() => setOpen(false)} className={PRIMARY}>{L("Vazgeç, kalsın", "Keep my account")}</button>
              <button type="submit" disabled={busy || !password || word.trim().toLocaleUpperCase(L("tr", "en")) !== expected} className={`${SECONDARY} !text-down`}>{busy ? L("Siliniyor…", "Deleting…") : L("Kalıcı olarak sil", "Delete for good")}</button>
            </div>
          </form>
        )}
      </div>
    </Panel>
  );
}

function SecurityContent() {
  const { L } = useNeuralLocale();
  return (
    <PageShell narrow back={{ href: "/account", label: L("Hesabın", "Your account") }} title={L("Güvenlik", "Security")}>
      <div className="space-y-5"><ChangePassword /><DeleteAccount /></div>
    </PageShell>
  );
}

export default function SettingsPage() {
  return <AuthGuard><SecurityContent /></AuthGuard>;
}
