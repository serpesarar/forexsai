"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ExternalLink, Loader2 } from "lucide-react";
import Turnstile from "react-turnstile";
import { useAuthStore } from "@/lib/auth/store";
import { feedback } from "@/lib/feedback";
import { useI18n } from "@/lib/i18n";
import { isNativePlatform } from "@/lib/mobile/nativeBridge";
import { authErrorText, useSiteCopy } from "@/lib/site";
import { postAuth } from "@/lib/site/authApi";
import { AuthShell } from "./AuthShell";
import { Button, ButtonLink } from "./Button";
import { CodeForm, CodeLead } from "./CodeForm";
import { Field, Notice, PasswordField } from "./Field";

const MIN_PASSWORD = 8;
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
/** Cloudflare'in her zaman geçen deneme anahtarı; gerçek anahtar ortam değişkeninden gelir. */
const TURNSTILE_KEY = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY || "1x00000000000000000000AA";
const TEXT_LINK = "font-medium text-brand underline-offset-4 hover:underline";

export function LoginView() {
  const copy = useSiteCopy();
  const { auth } = copy;
  const { locale } = useI18n();
  const router = useRouter();
  const login = useAuthStore((s) => s.login);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);

  const submit = async (e?: FormEvent) => {
    e?.preventDefault();
    if (!EMAIL.test(email.trim())) return setError("INVALID_EMAIL");
    setBusy(true);
    setError(null);
    const result = await login(email.trim(), password);
    if (result.success) {
      feedback.emit("success");
      router.push("/");
      return;
    }
    feedback.emit("error");
    setError(result.error_code ?? "UNKNOWN");
    setBusy(false);
  };

  const sendCode = async () => {
    setBusy(true);
    const reply = await postAuth("resend-verification", { email: email.trim(), language: locale });
    setBusy(false);
    if (reply.ok || reply.code === "RESEND_TOO_SOON") setVerifying(true);
    else setError(reply.code);
  };

  if (verifying) {
    return (
      <AuthShell title={auth.code.title} lead={<CodeLead email={email.trim()} />}>
        <CodeForm
          email={email.trim()}
          justSent
          onVerified={async () => {
            setVerifying(false);
            await submit();
          }}
        />
      </AuthShell>
    );
  }

  return (
    <AuthShell title={auth.login.title}>
      <form onSubmit={submit} noValidate className="space-y-5">
        {error && <Notice tone="error">{authErrorText(copy, error)}</Notice>}
        {error === "EMAIL_NOT_VERIFIED" && (
          <Button variant="secondary" loading={busy} onClick={sendCode} className="w-full">{auth.login.sendCode}</Button>
        )}
        <Field label={auth.email} type="email" autoComplete="email" inputMode="email" placeholder={auth.emailPlaceholder} value={email} onChange={(e) => setEmail(e.target.value)} />
        <PasswordField label={auth.password} autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)}
          aside={<Link href="/forgot-password" className="inline-flex min-h-[44px] items-center text-ink-2 underline-offset-4 hover:text-ink hover:underline">{auth.login.forgot}</Link>} />
        <Button type="submit" size="lg" loading={busy} disabled={!email || !password} className="w-full">
          {busy ? auth.login.submitting : auth.login.submit}
        </Button>
      </form>
      <p className="mt-7 text-[15px] text-ink-2">
        {auth.login.noAccount} <Link href="/signup" className={TEXT_LINK}>{auth.login.createAccount}</Link>
      </p>
      <DemoLogin />
    </AuthShell>
  );
}

/** Yalnız yerel geliştirme: NEXT_PUBLIC_DEMO_MODE açıkken sahte oturum. Üretim derlemesine girmez. */
function DemoLogin() {
  const router = useRouter();
  if (process.env.NODE_ENV !== "development" || process.env.NEXT_PUBLIC_DEMO_MODE !== "true") return null;
  const enter = () => {
    useAuthStore.setState({
      token: "demo-token-localhost-only",
      isAuthenticated: true,
      user: {
        id: "999", email: "demo@forexsai.com", full_name: "Demo Trader", membership_tier: "pro", tier_expires_at: null,
        referral_code: "DEMO999", referral_count: 0, email_verified: true, is_pro: true, can_use_claude: true,
      },
    });
    router.push("/");
  };
  return <Button variant="ghost" onClick={enter} className="mt-4 w-full">Demo (yalnız geliştirme)</Button>;
}

function Consent() {
  const { signup: s } = useSiteCopy().auth;
  const link = "text-ink-2 underline underline-offset-2 hover:text-ink";
  return (
    <p className="text-[14px] leading-5 text-ink-2">
      {s.consentBefore}<Link href="/terms" className={link}>{s.consentTerms}</Link>{s.consentMiddle}
      <Link href="/risk" className={link}>{s.consentRisk}</Link>{s.consentAfter}
      <Link href="/privacy" className={link}>{s.consentPrivacy}</Link>{s.consentEnd}
    </p>
  );
}

function VerifiedPanel() {
  const { code } = useSiteCopy().auth;
  return (
    <AuthShell title={code.successTitle} lead={code.successText}>
      <ButtonLink href="/login" size="lg" className="w-full">{code.login}</ButtonLink>
    </AuthShell>
  );
}

const WEB_SIGNUP = "https://www.forexsai.com/signup";

/**
 * Telefon uygulamasında kayıt sitede yapılır: bot doğrulaması (Turnstile) yalnız sitenin kendi adresinde çalışır,
 * uygulamanın yerel adresinde yüklenmez. Kişi hesabını tarayıcıda açar, dönüp burada giriş yapar.
 */
function AppSignup({ invite }: { invite: string }) {
  const { auth } = useSiteCopy();
  const { locale } = useI18n();
  const tr = locale === "tr";
  const steps = tr
    ? ["Tarayıcıda e-postanı ve şifreni yaz.", "E-postana gelen kodu gir.", "Uygulamaya dönüp giriş yap."]
    : ["Enter your email and a password in the browser.", "Type the code we email you.", "Come back to the app and sign in."];
  return (
    <AuthShell title={auth.signup.title} lead={auth.signup.lead}>
      <ol className="mb-8 space-y-4">
        {steps.map((step, i) => (
          <li key={step} className="flex items-center gap-4 text-[17px] leading-6">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-raised font-display font-bold text-brand" aria-hidden>{i + 1}</span>
            {step}
          </li>
        ))}
      </ol>
      <div className="space-y-3">
        <a href={invite ? `${WEB_SIGNUP}?ref=${encodeURIComponent(invite)}` : WEB_SIGNUP} target="_blank" rel="noopener"
          className="inline-flex h-[52px] w-full items-center justify-center gap-2 rounded-full bg-brand px-7 text-[17px] font-semibold text-canvas transition-colors hover:bg-brand/90">
          {tr ? "Tarayıcıda hesap aç" : "Create account in browser"}
          <ExternalLink size={18} aria-hidden />
        </a>
        <ButtonLink href="/login" variant="secondary" size="lg" className="w-full">{tr ? "Hesabım var, giriş yap" : "I have an account, sign in"}</ButtonLink>
      </div>
    </AuthShell>
  );
}

export function SignupView() {
  const invite = useSearchParams().get("ref")?.toUpperCase() ?? "";
  const [inApp, setInApp] = useState(false);
  useEffect(() => setInApp(isNativePlatform()), []);
  return inApp ? <AppSignup invite={invite} /> : <SignupForm initialInvite={invite} />;
}

function SignupForm({ initialInvite }: { initialInvite: string }) {
  const copy = useSiteCopy();
  const { auth } = copy;
  const { locale } = useI18n();
  const router = useRouter();
  const login = useAuthStore((s) => s.login);
  const [form, setForm] = useState({ email: "", password: "", fullName: "", invite: initialInvite });
  const [captcha, setCaptcha] = useState<string | null>(null);
  const [captchaRound, setCaptchaRound] = useState(0);
  const [step, setStep] = useState<"form" | "code" | "done">("form");
  const [codeSent, setCodeSent] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const email = form.email.trim();
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: e.target.value }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!EMAIL.test(email)) return setError("INVALID_EMAIL");
    if (form.password.length < MIN_PASSWORD) return setError("WEAK_PASSWORD");
    setBusy(true);
    setError(null);
    const reply = await postAuth<{ verification_sent?: boolean }>("signup", {
      email, password: form.password, full_name: form.fullName.trim() || null,
      referral_code: form.invite.trim() || null, turnstile_token: captcha, language: locale,
    });
    setBusy(false);
    if (reply.ok) {
      feedback.emit("success");
      setCodeSent(reply.data?.verification_sent !== false);
      return setStep("code");
    }
    feedback.emit("error");
    setError(reply.code);
    // Doğrulama anahtarı tek kullanımlık: başarısız denemeden sonra yenisi gerekir.
    setCaptcha(null);
    setCaptchaRound((n) => n + 1);
  };

  if (step === "done") return <VerifiedPanel />;
  if (step === "code") {
    return (
      <AuthShell title={auth.code.title} lead={codeSent ? <CodeLead email={email} /> : auth.code.notSent}>
        <CodeForm
          email={email}
          justSent={codeSent}
          onVerified={async () => {
            const result = await login(email, form.password);
            if (result.success) router.push("/");
            else setStep("done");
          }}
        />
      </AuthShell>
    );
  }

  return (
    <AuthShell title={auth.signup.title} lead={auth.signup.lead}>
      <form onSubmit={submit} noValidate className="space-y-5">
        {error && <Notice tone="error">{authErrorText(copy, error)}</Notice>}
        <Field label={auth.email} type="email" autoComplete="email" inputMode="email" placeholder={auth.emailPlaceholder} value={form.email} onChange={set("email")} />
        <PasswordField label={auth.password} hint={auth.passwordHint} autoComplete="new-password" value={form.password} onChange={set("password")} />
        <Field label={auth.signup.fullName} note={auth.optional} autoComplete="name" maxLength={100} placeholder={auth.signup.fullNamePlaceholder} value={form.fullName} onChange={set("fullName")} />
        <Field label={auth.signup.invite} note={auth.optional} autoComplete="off" maxLength={20} value={form.invite}
          onChange={(e) => setForm((f) => ({ ...f, invite: e.target.value.replace(/\s/g, "").toLocaleUpperCase("en-US") }))} />
        <div className="min-h-[65px]">
          <Turnstile key={`${captchaRound}-${locale}`} sitekey={TURNSTILE_KEY} theme="dark" size="flexible" language={locale}
            onVerify={setCaptcha} onExpire={() => setCaptcha(null)} onError={() => setCaptcha(null)} />
        </div>
        <Button type="submit" size="lg" loading={busy} disabled={!captcha || !form.email || !form.password} className="w-full">
          {busy ? auth.signup.submitting : auth.signup.submit}
        </Button>
        {!captcha && <p className="text-center text-[14px] text-ink-2">{auth.signup.captchaWaiting}</p>}
        <Consent />
      </form>
      <p className="mt-7 text-[15px] text-ink-2">
        {auth.signup.haveAccount} <Link href="/login" className={TEXT_LINK}>{auth.signup.login}</Link>
      </p>
    </AuthShell>
  );
}

/** E-posta adresini alıp verilen uca gönderen tek alanlı form. */
function EmailForm({ endpoint, submitLabel, busyLabel, onSent, toleratedCode }: {
  endpoint: string; submitLabel: string; busyLabel: string; onSent: (email: string) => void; toleratedCode?: string;
}) {
  const copy = useSiteCopy();
  const { locale } = useI18n();
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const value = email.trim();
    if (!EMAIL.test(value)) return setError("INVALID_EMAIL");
    setBusy(true);
    setError(null);
    const reply = await postAuth(endpoint, { email: value, language: locale });
    setBusy(false);
    if (reply.ok || (toleratedCode && reply.code === toleratedCode)) return onSent(value);
    feedback.emit("error");
    setError(reply.code);
  };

  return (
    <form onSubmit={submit} noValidate className="space-y-5">
      {error && <Notice tone="error">{authErrorText(copy, error)}</Notice>}
      <Field label={copy.auth.email} type="email" autoComplete="email" inputMode="email" placeholder={copy.auth.emailPlaceholder} value={email} onChange={(e) => setEmail(e.target.value)} />
      <Button type="submit" size="lg" loading={busy} disabled={!email} className="w-full">{busy ? busyLabel : submitLabel}</Button>
    </form>
  );
}

export function VerifyEmailView() {
  const copy = useSiteCopy();
  const { auth } = copy;
  const token = useSearchParams().get("token");
  const started = useRef(false);
  const [state, setState] = useState<"checking" | "email" | "code" | "done">(token ? "checking" : "email");
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token || started.current) return;
    started.current = true; // bağlantı tek kullanımlık; geliştirme modunun çift çağrısı ikinciyi geçersiz bulur
    void postAuth("verify-email", { token }).then((reply) => {
      setError(reply.code);
      setState(reply.ok ? "done" : "email");
    });
  }, [token]);

  if (state === "done") return <VerifiedPanel />;
  if (state === "checking") {
    return (
      <AuthShell title={auth.code.title} lead={auth.verifyLink.checking}>
        <Loader2 size={28} className="animate-spin text-brand" aria-hidden />
      </AuthShell>
    );
  }
  if (state === "code") {
    return (
      <AuthShell title={auth.code.title} lead={<CodeLead email={email} />}>
        <CodeForm email={email} justSent onVerified={() => setState("done")} />
      </AuthShell>
    );
  }
  return (
    <AuthShell title={error ? auth.verifyLink.failedTitle : auth.code.title} lead={error ? authErrorText(copy, error) : undefined}>
      <EmailForm
        endpoint="resend-verification"
        toleratedCode="RESEND_TOO_SOON"
        submitLabel={auth.login.sendCode}
        busyLabel={auth.forgot.submitting}
        onSent={(value) => {
          setEmail(value);
          setState("code");
        }}
      />
    </AuthShell>
  );
}

export function ForgotPasswordView() {
  const { forgot } = useSiteCopy().auth;
  const [sent, setSent] = useState(false);
  return (
    <AuthShell title={sent ? forgot.sentTitle : forgot.title} lead={sent ? forgot.sentText : forgot.lead}>
      {!sent && <EmailForm endpoint="forgot-password" submitLabel={forgot.submit} busyLabel={forgot.submitting} onSent={() => setSent(true)} />}
      <ButtonLink href="/login" variant={sent ? "primary" : "ghost"} size="lg" className="mt-3 w-full">{forgot.backToLogin}</ButtonLink>
    </AuthShell>
  );
}

export function ResetPasswordView() {
  const copy = useSiteCopy();
  const { auth } = copy;
  const { reset } = auth;
  const token = useSearchParams().get("token");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [state, setState] = useState<"form" | "done" | "invalid">(token ? "form" : "invalid");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (password.length < MIN_PASSWORD) return setError("WEAK_PASSWORD");
    if (password !== confirm) return setError("PASSWORD_MISMATCH");
    setBusy(true);
    setError(null);
    const reply = await postAuth("reset-password", { token, new_password: password });
    setBusy(false);
    feedback.emit(reply.ok ? "success" : "error");
    if (reply.ok) setState("done");
    else if (reply.code === "INVALID_LINK") setState("invalid");
    else setError(reply.code);
  };

  if (state === "invalid") {
    return (
      <AuthShell title={reset.invalidTitle} lead={reset.invalidText}>
        <ButtonLink href="/forgot-password" size="lg" className="w-full">{reset.requestNew}</ButtonLink>
      </AuthShell>
    );
  }
  if (state === "done") {
    return (
      <AuthShell title={reset.successTitle} lead={reset.successText}>
        <ButtonLink href="/login" size="lg" className="w-full">{auth.login.submit}</ButtonLink>
      </AuthShell>
    );
  }
  return (
    <AuthShell title={reset.title}>
      <form onSubmit={submit} noValidate className="space-y-5">
        {error && <Notice tone="error">{authErrorText(copy, error)}</Notice>}
        <PasswordField label={reset.newPassword} hint={auth.passwordHint} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        <PasswordField label={reset.confirm} autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
        <Button type="submit" size="lg" loading={busy} disabled={!password || !confirm} className="w-full">{busy ? reset.submitting : reset.submit}</Button>
      </form>
    </AuthShell>
  );
}
