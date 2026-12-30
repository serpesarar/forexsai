"use client";

/** Hesap menüsü. Dil ve ses gibi bir kez ayarlanan tercihler de burada durur, üst çubuğu kalabalıklaştırmaz. */
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Bell, CircleHelp, Crown, LogOut, Palette, Settings, UserRound, Volume2, VolumeX } from "lucide-react";
import { useNeuralLocale } from "@/components/neural/i18n";
import { Menu, MenuLink } from "@/components/ui/Menu";
import { Segmented } from "@/components/ui/Segmented";
import { useI18n } from "@/lib/i18n";
import { useAuthStore, useIsAuthenticated, useMembershipTier, useUser } from "@/lib/auth/store";
import { unlockAudio } from "@/lib/feedback/audio";
import { useFeedbackPreferences } from "@/lib/feedback/preferences";

const TIERS: Record<string, readonly [string, string]> = {
  free: ["Ücretsiz üyelik", "Free plan"],
  pro: ["Pro üyelik", "Pro plan"],
  enterprise: ["Kurumsal üyelik", "Enterprise plan"],
  admin: ["Yönetici", "Admin"],
};

export default function UserMenu() {
  const router = useRouter();
  const { L } = useNeuralLocale();
  const { locale, setLocale } = useI18n();
  const user = useUser();
  const isAuthenticated = useIsAuthenticated();
  const tier = useMembershipTier();
  const { logout, _hasHydrated } = useAuthStore();
  const { soundEnabled, update } = useFeedbackPreferences();
  const [copied, setCopied] = useState(false);

  if (!_hasHydrated) return <div className="h-11 w-11 animate-pulse rounded-full bg-raised" aria-hidden />;

  if (!isAuthenticated) {
    return (
      <div className="flex items-center gap-2">
        <Link href="/login" className="flex h-11 items-center whitespace-nowrap rounded-full px-4 text-[15px] font-medium text-ink-2 hover:text-ink">{L("Giriş yap", "Sign in")}</Link>
        <Link href="/signup" className="hidden h-11 items-center whitespace-nowrap rounded-full bg-brand px-5 text-[15px] font-semibold text-canvas hover:bg-brand/90 sm:flex">{L("Üye ol", "Sign up")}</Link>
      </div>
    );
  }

  const name = user?.full_name || user?.email?.split("@")[0] || L("Hesabım", "My account");
  const links = [
    { href: "/account", icon: <UserRound size={20} />, title: L("Profilim", "My profile") },
    { href: "/account/settings", icon: <Settings size={20} />, title: L("Hesap ayarları", "Account settings") },
    { href: "/account/notifications", icon: <Bell size={20} />, title: L("Bildirimler", "Notifications") },
    { href: "/account/appearance", icon: <Palette size={20} />, title: L("Görünüm", "Appearance") },
    { href: "/help", icon: <CircleHelp size={20} />, title: L("Yardım", "Help") },
    ...(tier === "free" ? [{ href: "/pricing", icon: <Crown size={20} />, title: L("Pro'ya geç", "Go Pro") }] : []),
  ];

  return (
    <Menu
      align="right"
      label={L(`Hesap menüsü, ${name}`, `Account menu, ${name}`)}
      triggerClassName="flex h-11 w-11 items-center justify-center rounded-full bg-raised font-display text-lg font-bold text-ink transition-colors hover:bg-overlay"
      trigger={() => name[0].toLocaleUpperCase(locale)}
    >
      {(close) => (
        <>
          <div className="px-3 pb-3 pt-2">
            <p className="truncate font-display text-lg font-bold">{name}</p>
            <p className="truncate text-[13px] text-ink-2">{user?.email}</p>
            <p className="mt-1 text-[13px] text-brand">{L(...(TIERS[tier] ?? TIERS.free))}</p>
          </div>

          {links.map((l) => <MenuLink key={l.href} {...l} onClick={close} />)}

          <div className="mt-2 flex items-center justify-between gap-2 border-t border-line/10 px-3 pt-3">
            <span className="text-[15px]">{L("Dil", "Language")}</span>
            <Segmented label={L("Dil", "Language")} value={locale} onChange={setLocale} options={[{ value: "tr", label: "Türkçe" }, { value: "en", label: "English" }]} />
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={soundEnabled}
            onClick={() => {
              if (!soundEnabled) unlockAudio();
              update({ soundEnabled: !soundEnabled });
            }}
            className="mt-1 flex min-h-[48px] w-full items-center gap-3 rounded-2xl px-3 text-left text-[15px] hover:bg-ink/[0.07]"
          >
            {soundEnabled ? <Volume2 size={20} className="text-ink-2" aria-hidden /> : <VolumeX size={20} className="text-ink-2" aria-hidden />}
            <span className="flex-1">{L("Arayüz sesleri", "Interface sounds")}</span>
            <span className="text-[13px] text-ink-2">{soundEnabled ? L("Açık", "On") : L("Kapalı", "Off")}</span>
          </button>

          {user?.referral_code && (
            <button
              type="button"
              onClick={() => navigator.clipboard.writeText(user.referral_code).then(() => setCopied(true)).catch(() => {})}
              className="flex min-h-[48px] w-full items-center justify-between gap-3 rounded-2xl px-3 text-left text-[15px] hover:bg-ink/[0.07]"
            >
              <span>
                {L("Davet kodun", "Your invite code")}
                <span className="block text-[13px] text-ink-2">{user.referral_code} · {L(`${user.referral_count} kişi katıldı`, `${user.referral_count} joined`)}</span>
              </span>
              <span className="text-[13px] font-semibold text-brand" aria-live="polite">{copied ? L("Kopyalandı", "Copied") : L("Kopyala", "Copy")}</span>
            </button>
          )}

          <button
            type="button"
            onClick={async () => {
              close();
              await logout();
              router.push("/");
            }}
            className="mt-2 flex min-h-[48px] w-full items-center gap-3 rounded-2xl border-t border-line/10 px-3 text-[15px] hover:bg-ink/[0.07]"
          >
            <LogOut size={20} className="text-ink-2" aria-hidden />
            {L("Çıkış yap", "Sign out")}
          </button>
        </>
      )}
    </Menu>
  );
}
