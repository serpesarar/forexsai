"use client";

import { ChevronDown, Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Mascot } from "@/components/feedback/Mascot";
import { useNeuralLocale } from "@/components/neural/i18n";
import { FIELD, PageShell, Panel, PRIMARY, SECONDARY } from "@/components/ui/PageShell";
import { SUPPORT_EMAIL } from "@/lib/auth/accountApi";

type Bi = [tr: string, en: string];
const FAQ: { q: Bi; a: Bi }[] = [
  { q: ["Burada ne görüyorum?", "What am I looking at?"], a: ["Altı ayrı model aynı piyasaya bakıyor ve her biri kendi görüşünü söylüyor. Kaçı yükseliş, kaçı düşüş bekliyor, kaçı kararsız; hepsini tek cümlede özetliyoruz.", "Six separate models look at the same market and each gives its own view. We sum up in one sentence how many expect a rise, how many a fall, and how many aren't sure."] },
  { q: ["Bu görüşlere güvenip işlem yapabilir miyim?", "Can I trade on these opinions?"], a: ["Görüşler yanılabilir ve yatırım tavsiyesi değildir. Her modelin geçmişte ne kadar tuttuğunu yanında yazıyoruz. Karar ve risk sana ait; kaybetmeyi göze alamayacağın parayla işlem yapma.", "They can be wrong and they aren't investment advice. We show how often each model has been right. The decision and the risk are yours; don't trade money you can't afford to lose."] },
  { q: ["Modeller neden bazen birbirini tutmuyor?", "Why do the models disagree?"], a: ["Her biri başka bir şeye bakıyor: kimi fiyatın gidişine, kimi habere, kimi geçmişteki benzer günlere. Anlaşamadıkları zaman piyasa da kararsız olabilir; bunu saklamıyoruz.", "Each looks at something different: price trend, news, or similar days in the past. When they disagree the market may be undecided too, and we don't hide that."] },
  { q: ["Sai kim, adı nereden geliyor?", "Who is Sai, and where does the name come from?"], a: ["Sana eşlik eden küçük gergedan. “Sai” Japoncada gergedan demek; ForexSAI adı da oradan gelir. Keyfi piyasaya göre değil, sayfanın durumuna göre değişir: veri yoksa uyur, bir şey ters giderse endişelenir. İstersen ayarlardan kapatabilirsin.", "The little rhino that keeps you company. “Sai” is Japanese for rhinoceros, and that's where ForexSAI comes from. Its mood follows the page, not the market: it sleeps when there's no data and worries when something goes wrong. You can turn it off in settings."] },
  { q: ["Fiyat bir yere gelince haber alabilir miyim?", "Can I be told when the price reaches a level?"], a: ["Evet. Alarmlar sayfasında bir fiyat ya da saat seç, Telegram'dan haber verelim. Şimdilik yalnız yönetici hesaplarında açık.", "Yes. Pick a price or a time on the Alerts page and we'll message you on Telegram. For now this is only open to administrator accounts."] },
  { q: ["Arkadaşımı çağırırsam ne oluyor?", "What happens when I invite a friend?"], a: ["Hesabındaki kodu paylaş. Beş kişi bu kodla kaydolunca yedi gün Pro kazanırsın.", "Share the code in your account. When five people sign up with it, you get seven days of Pro."] },
  { q: ["Animasyonlar gözümü yoruyor", "The animations bother me"], a: ["Hesap → Ses, titreşim ve hareket bölümünden hareketi azaltabilirsin. Cihazında zaten azaltılmış hareket açıksa ona uyarız.", "Reduce motion under Account → Sound, haptics and motion. If your device already asks for reduced motion, we follow it."] },
];

export default function HelpPage() {
  const { L, locale } = useNeuralLocale();
  const [query, setQuery] = useState("");
  const q = query.trim().toLocaleLowerCase(locale);
  const shown = FAQ.filter((f) => `${L(...f.q)} ${L(...f.a)}`.toLocaleLowerCase(locale).includes(q));
  return (
    <PageShell narrow title={L("Nerede takıldın?", "Where are you stuck?")}>
      <label className="relative mb-5 block">
        <span className="sr-only">{L("Sorularda ara", "Search the questions")}</span>
        <Search size={20} className="absolute left-5 top-1/2 -translate-y-1/2 text-ink-2" aria-hidden />
        <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={L("Sorularda ara", "Search the questions")} className={`${FIELD} !rounded-full !pl-[52px] placeholder:!text-ink-2`} />
      </label>
      <Panel className="p-2">
        {shown.length === 0 && <p role="status" className="p-8 text-center text-[16px] text-ink-2">{L("Bunu bulamadık. Bize yazarsan yanıtlayalım.", "We couldn't find that. Write to us and we'll answer.")}</p>}
        {shown.map((f) => (
          <details key={f.q[1]} className="group rounded-2xl open:bg-raised">
            <summary className="flex min-h-[60px] cursor-pointer list-none items-center justify-between gap-4 rounded-2xl px-4 text-[17px] font-medium hover:bg-raised [&::-webkit-details-marker]:hidden">
              {L(...f.q)} <ChevronDown size={20} className="shrink-0 text-ink-2 transition-transform group-open:rotate-180" aria-hidden />
            </summary>
            <p className="px-4 pb-5 text-[16px] leading-7 text-ink-2">{L(...f.a)}</p>
          </details>
        ))}
      </Panel>
      <Panel className="mt-5 flex flex-col items-center gap-5 p-8 text-center sm:flex-row sm:text-left">
        <Mascot size={88} mood="happy" />
        <div className="flex-1"><h2 className="font-display !text-[22px] !font-bold">{L("Yanıtı bulamadın mı?", "Didn't find it?")}</h2><p className="mt-1 text-[16px] text-ink-2">{L("Yaz, bir insan okusun.", "Write to us; a person reads it.")} {SUPPORT_EMAIL}</p></div>
        <div className="flex flex-wrap justify-center gap-3">
          <a href={`mailto:${SUPPORT_EMAIL}`} className={PRIMARY}>{L("E-posta yaz", "Send an email")}</a>
          <a href="https://t.me/forexsai" target="_blank" rel="noopener noreferrer" className={SECONDARY}>Telegram</a>
        </div>
      </Panel>
      <p className="mt-8 flex flex-wrap gap-x-6 text-[15px] text-ink-2">
        {([["/terms", L("Kullanım koşulları", "Terms of use")], ["/privacy", L("Gizlilik", "Privacy")], ["/risk", L("Risk bildirimi", "Risk disclosure")]] as const).map(([href, label]) => <Link key={href} href={href} className="inline-flex min-h-[44px] items-center hover:text-ink">{label}</Link>)}
      </p>
    </PageShell>
  );
}
