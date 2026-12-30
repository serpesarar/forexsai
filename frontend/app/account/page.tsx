"use client";

import { AudioLines, Bell, Check, ChevronRight, Copy, Palette, ShieldCheck, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import AuthGuard from "@/components/AuthGuard";
import { Mascot } from "@/components/feedback/Mascot";
import { useNeuralLocale } from "@/components/neural/i18n";
import { FIELD, PageShell, Panel, PRIMARY, SECONDARY } from "@/components/ui/PageShell";
import { accountRequest, useAccountError } from "@/lib/auth/accountApi";
import { useAuthStore, useUser } from "@/lib/auth/store";

/** Sunucudaki kural: 5 davet = 7 gün Pro (auth_service.REFERRAL_REWARD_*). */
const INVITES_FOR_REWARD = 5;
const REWARD_DAYS = 7;

function Profile() {
  const { L, locale } = useNeuralLocale();
  const user = useUser();
  const refreshUser = useAuthStore((s) => s.refreshUser);
  const explain = useAccountError();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!user) return null;
  const firstName = user.full_name?.split(" ")[0];
  const pro = user.membership_tier !== "free";
  const until = user.tier_expires_at && new Date(user.tier_expires_at).toLocaleDateString(locale === "tr" ? "tr-TR" : "en-GB", { day: "numeric", month: "long", year: "numeric" });

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await accountRequest("/api/auth/profile", "PUT", { full_name: name.trim() });
      await refreshUser();
      setEditing(false);
    } catch (err) {
      setError(explain(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Panel className="p-6 md:p-8">
      <div className="flex flex-col gap-6 sm:flex-row sm:items-center">
        <Mascot size={104} label={L("Fitil'e dokun", "Tap Fitil")} />
        <div className="min-w-0 flex-1">
          <h2 className="break-words font-display !text-[28px] !font-bold !leading-tight">{firstName ? L(`Selam ${firstName}`, `Hi ${firstName}`) : L("Selam", "Hi there")}</h2>
          <p className="mt-1 break-all text-[16px] text-ink-2">{user.email}{!user.email_verified && <span className="text-warn"> · {L("henüz doğrulanmadı", "not verified yet")}</span>}</p>
          <p className="mt-1 text-[16px] text-ink-2">
            {pro ? L("Pro üyesin", "You're on Pro") : L("Ücretsiz üyesin", "You're on the free plan")}{until && L(`, ${until} tarihine kadar`, ` until ${until}`)}.
          </p>
        </div>
        {!editing && <button type="button" onClick={() => { setName(user.full_name || ""); setEditing(true); }} className={SECONDARY}>{L("Adını değiştir", "Change name")}</button>}
      </div>
      {editing && (
        <form onSubmit={(e) => void save(e)} className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-end">
          <label className="flex-1"><span className="mb-1.5 block text-[15px] text-ink-2">{L("Adın", "Your name")}</span><input required autoFocus autoComplete="name" className={FIELD} value={name} onChange={(e) => setName(e.target.value)} /></label>
          <button type="submit" disabled={busy || !name.trim()} className={PRIMARY}>{L("Kaydet", "Save")}</button>
          <button type="button" onClick={() => setEditing(false)} className={SECONDARY}>{L("Vazgeç", "Cancel")}</button>
        </form>
      )}
      {error && <p role="alert" className="mt-3 text-[16px] text-down">{error}</p>}
      {!pro && <Link href="/pricing" className={`${PRIMARY} mt-6`}>{L("Pro'da neler var?", "What's in Pro?")}</Link>}
    </Panel>
  );
}

function Invite() {
  const { L } = useNeuralLocale();
  const user = useUser();
  const [copied, setCopied] = useState(false);
  if (!user?.referral_code) return null;
  const copy = async () => {
    await navigator.clipboard.writeText(user.referral_code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };
  return (
    <Panel title={L("Bir arkadaşını çağır", "Bring a friend")} note={L(`${INVITES_FOR_REWARD} kişi kodunla kaydolunca ${REWARD_DAYS} gün Pro bizden. Şimdiye kadar ${user.referral_count} kişi geldi.`, `When ${INVITES_FOR_REWARD} people sign up with your code, ${REWARD_DAYS} days of Pro are on us. ${user.referral_count} so far.`)}>
      <div className="flex flex-wrap items-center gap-3 p-6 pt-4">
        <code className="min-w-0 flex-1 rounded-2xl bg-well px-5 py-3 font-display text-[22px] font-bold">{user.referral_code}</code>
        <button type="button" onClick={() => void copy()} className={SECONDARY}>
          {copied ? <Check size={20} aria-hidden /> : <Copy size={20} aria-hidden />}<span aria-live="polite">{copied ? L("Kopyalandı", "Copied") : L("Kodu kopyala", "Copy code")}</span>
        </button>
      </div>
    </Panel>
  );
}

function AccountContent() {
  const { L } = useNeuralLocale();
  const links: { href: string; icon: LucideIcon; title: string; hint: string }[] = [
    { href: "/account/notifications", icon: Bell, title: L("Bildirimler ve telefon", "Notifications and phone"), hint: L("Ne zaman haber verelim, ne zaman susalım", "When to tell you, when to stay quiet") },
    { href: "/account/appearance", icon: Palette, title: L("Dil", "Language"), hint: L("Türkçe ya da İngilizce", "Turkish or English") },
    { href: "/account/feedback", icon: AudioLines, title: L("Ses, titreşim ve hareket", "Sound, haptics and motion"), hint: L("Fitil'i ve hareketleri aç, kapat", "Turn Fitil and motion on or off") },
    { href: "/account/settings", icon: ShieldCheck, title: L("Güvenlik", "Security"), hint: L("Şifren ve hesabını silme", "Your password and deleting your account") },
  ];
  return (
    <PageShell narrow title={L("Hesabın", "Your account")}>
      <div className="space-y-5">
        <Profile />
        <Panel>
          <ul className="p-2">
            {links.map(({ href, icon: Icon, title, hint }) => (
              <li key={href}>
                <Link href={href} className="flex min-h-[72px] items-center gap-4 rounded-2xl px-4 py-3 hover:bg-raised">
                  <Icon size={22} className="shrink-0 text-ink-2" aria-hidden />
                  <span className="min-w-0 flex-1"><span className="block text-[17px] font-medium">{title}</span><span className="block text-[15px] text-ink-2">{hint}</span></span>
                  <ChevronRight size={20} className="shrink-0 text-ink-2" aria-hidden />
                </Link>
              </li>
            ))}
          </ul>
        </Panel>
        <Invite />
      </div>
    </PageShell>
  );
}

export default function AccountPage() {
  return <AuthGuard><AccountContent /></AuthGuard>;
}
