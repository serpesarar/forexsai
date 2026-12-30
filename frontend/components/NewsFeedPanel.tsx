"use client";

/**
 * Canlı haber akışı. Başlık yapay zekâ beklemeden görünür. Yön etiketi bilinçli olarak YOK: HB-01 olay çalışmasında
 * 2026-03→05 AI yön etiketlerinin 28 hücresinden hiçbiri geçmedi; bu ekran bilgi amaçlıdır.
 */
import { memo, useState } from "react";
import { ExternalLink } from "lucide-react";

import { type NewsStory, type SourceScore, useNewsSources, useNewsStatus, useNewsStream, useRepoScorecard } from "@/lib/api/newsFeed";
import type { NewsImportance } from "@/lib/api/newsReactions";
import ImportanceFilter from "@/components/news/ImportanceFilter";
import { IMPORTANCE } from "@/components/news/newsImpactStyle";
import { type LFn, useNeuralLocale } from "@/components/neural/i18n";
import { Details, LoadingRows, Pills, StateMessage } from "@/components/ui/PageShell";
import { useMembershipTier } from "@/lib/auth/store";
import { marketName, SIGNAL_PAGES } from "@/lib/market/names";
import { quietReason, sourceText } from "@/lib/market/newsText";
import { formatNumber, wholePercent } from "@/lib/market/format";

const MIN_RACES_FOR_RANK = 30;
const STALE_S = 300;
const CONFIRMATION: Record<NewsStory["confirmation"], [string, string] | null> = { official: ["Resmi açıklama", "Official"], reported: null, unconfirmed: ["Doğrulanmadı", "Unconfirmed"] };
const EVENT: Record<string, [string, string]> = {
  cb_decision: ["Faiz kararı", "Rate decision"], cb_speak: ["Merkez bankası", "Central bank"], macro_print: ["Ekonomik veri", "Economic data"], tariff_trade: ["Gümrük ve ticaret", "Tariffs and trade"],
  energy: ["Enerji", "Energy"], metals: ["Metaller", "Metals"], geopolitics: ["Dünya siyaseti", "Geopolitics"], politics_us: ["ABD siyaseti", "US politics"], big_tech: ["Büyük teknoloji", "Big tech"],
  germany_eu: ["Almanya ve AB", "Germany and EU"], market_move: ["Piyasa", "Market"], other: ["Diğer", "Other"],
};

function ago(iso: string, L: LFn, locale: string): string {
  const min = Math.floor((Date.now() - Date.parse(iso)) / 60_000);
  if (min < 1) return L("şimdi", "just now");
  if (min < 60) return L(`${min} dk önce`, `${min} min ago`);
  return new Date(iso).toLocaleString(locale === "tr" ? "tr-TR" : "en-GB", { ...(min > 720 && { day: "numeric", month: "short" }), hour: "2-digit", minute: "2-digit" });
}

const StoryRow = memo(function StoryRow({ story }: { story: NewsStory }) {
  const { L, locale } = useNeuralLocale();
  const tr = locale === "tr";
  const big = story.urgency === "breaking" || story.importance === "critical" || story.importance === "high";
  const confirmation = CONFIRMATION[story.confirmation];
  const Headline = <span lang="en">{story.headline}</span>;
  return (
    <li className="rounded-3xl bg-panel px-6 py-5">
      <p className="mb-2 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[14px] text-ink-2">
        {big && story.importance && <span className={`rounded-full px-2.5 py-0.5 font-semibold ${IMPORTANCE[story.importance].badge}`}>{story.urgency === "breaking" ? L("Son dakika", "Breaking") : L(...IMPORTANCE[story.importance].label)}</span>}
        <span>{L(...(EVENT[story.event_type] ?? EVENT.other))}</span>
        <time dateTime={story.display_at} className="ml-auto">{ago(story.display_at, L, locale)}</time>
      </p>
      <h2 className="text-[18px] font-medium leading-7">
        {story.url ? (
          <a href={story.url} target="_blank" rel="noreferrer noopener" className="break-words [overflow-wrap:anywhere] hover:underline hover:underline-offset-4">
            {Headline} <ExternalLink size={14} className="ml-0.5 inline text-ink-2" aria-label={L("yeni sekmede açılır", "opens in a new tab")} />
          </a>
        ) : Headline}
      </h2>
      <p className="mt-2 text-[14px] leading-6 text-ink-2">
        {[
          sourceText(story.first_source_name, tr),
          story.n_sources > 1 && L(`${story.n_sources} kaynakta aynı haber`, `same story from ${story.n_sources} sources`),
          confirmation && L(...confirmation),
          story.symbols.length > 0 && L(`İlgili: ${story.symbols.map((s) => marketName(s, tr)).join(", ")}`, `Related: ${story.symbols.map((s) => marketName(s, tr)).join(", ")}`),
        ].filter(Boolean).join(" · ")}
      </p>
    </li>
  );
});

function SourceTable({ rows }: { rows: SourceScore[] }) {
  const { L, locale } = useNeuralLocale();
  const seconds = (v: number) => (v < 90 ? L(`${Math.round(v)} sn`, `${Math.round(v)} s`) : L(`${formatNumber(v / 60, 1)} dk`, `${formatNumber(v / 60, 1)} min`));
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[480px] text-left text-[15px]">
        <thead className="text-ink-2">
          <tr>
            <th className="py-2.5 pr-3 font-medium">{L("Kaynak", "Source")}</th>
            <th className="px-3 py-2.5 text-right font-medium">{L("İlk getirme", "First to report")}</th>
            <th className="px-3 py-2.5 text-right font-medium">{L("Geride kalma", "Typical delay")}</th>
            <th className="py-2.5 pl-3 text-right font-medium">{L("Durum", "Status")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line/[0.08]">
          {rows.map((r) => {
            const stale = r.last_ok_ago_s === null || r.last_ok_ago_s > STALE_S;
            const ranked = r.races >= MIN_RACES_FOR_RANK;
            return (
              <tr key={r.id}>
                <td className="py-2.5 pr-3">{sourceText(r.name, locale === "tr")}{r.unofficial && "*"}</td>
                <td className="px-3 py-2.5 text-right tabular-nums">{ranked && r.first_rate !== null ? wholePercent(r.first_rate * 100) : <span className="text-ink-2">{L("henüz az haber", "too few yet")}</span>}</td>
                <td className="px-3 py-2.5 text-right tabular-nums">{ranked && r.lag_adj_p50_s !== null ? seconds(r.lag_adj_p50_s) : "—"}</td>
                <td className={`py-2.5 pl-3 text-right ${stale ? "text-warn" : "text-up"}`}>{stale ? (r.last_error ? L("sorunlu", "problem") : L("bekliyor", "waiting")) : L("çalışıyor", "working")}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Sources() {
  const { L, locale } = useNeuralLocale();
  const sources = useNewsSources();
  const status = useNewsStatus();
  const push = status.data?.telegram_push;
  if (sources.isLoading) return <LoadingRows rows={3} />;
  if (!sources.data) return <p className="text-ink-2">{L("Kaynak listesi alınamadı.", "The source list couldn't be loaded.")}</p>;
  const off = [...(status.data?.silent_sources ?? []), ...sources.data.inactive];
  return (
    <div className="space-y-5 text-[15px] leading-6 text-ink-2">
      <p>{L("Aynı haberi birden çok kaynak gördüğünde hangisinin önce getirdiğini sayıyoruz. Yalnız bu listedekileri birbiriyle karşılaştırır. * resmi yayın akışı değil.", "When several sources carry the same story we count who had it first. This only compares the sources on this list. * not an official feed.")}</p>
      <div className="text-ink"><SourceTable rows={sources.data.sources} /></div>
      {push && !push.configured && <p>{L("Telegram kanalları anlık bağlantıyla değil, web sayfasından okunuyor.", "Telegram channels are read from their web page, not a live connection.")}</p>}
      {off.length > 0 && (
        <div>
          <p className="font-medium text-ink">{L("Şu an haber gelmeyenler", "Quiet or switched off")}</p>
          {off.map((s) => <p key={s.id}>{sourceText(s.name, locale === "tr")}: {quietReason(s.reason, locale === "tr")}</p>)}
        </div>
      )}
    </div>
  );
}

/** Geliştirici notu; yalnız yönetici görür. */
function RepoScorecard() {
  const { data } = useRepoScorecard();
  if (!data?.repolar.length) return <p className="text-ink-2">Karne henüz yok.</p>;
  return (
    <ul className="divide-y divide-line/[0.08] text-[15px]">
      {data.repolar.map((r) => (
        <li key={r.repo} className="py-3">
          <a href={r.url} target="_blank" rel="noreferrer noopener" className="font-medium hover:underline">{r.repo}</a> <span className="text-ink-2">· {r.puan} puan · {r.karar_tr}</span>
          <p className="text-ink-2">{r.kullanim} {r.kar_kaniti}</p>
        </li>
      ))}
    </ul>
  );
}

export default function NewsFeedPanel() {
  const { L, locale } = useNeuralLocale();
  const [symbol, setSymbol] = useState<string>("");
  const [importance, setImportance] = useState<NewsImportance>("medium");
  const { items, loading, error, live } = useNewsStream(symbol || null, importance);
  const status = useNewsStatus();
  const isAdmin = useMembershipTier() === "admin";

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2">
        <Pills<string> label={L("Piyasa", "Market")} value={symbol} onChange={setSymbol}
          options={[{ value: "", label: L("Tümü", "All") }, ...SIGNAL_PAGES.map((p) => ({ value: p.symbol as string, label: marketName(p.symbol, locale === "tr") }))]} />
        <ImportanceFilter value={importance} onChange={setImportance} />
      </div>
      {status.data && !status.data.running ? <StateMessage mood="worried">{L("Haber servisi şu an kapalı.", "The news service is off right now.")}</StateMessage>
        : loading ? <LoadingRows />
        : error ? <StateMessage mood="worried">{L("Haberleri şu an alamadık. Birazdan yeniden deneyeceğiz.", "We couldn't load the news. We'll try again shortly.")}</StateMessage>
        : items.length === 0 ? <StateMessage>{L("Bu seçime uyan haber yok. Süzgeci biraz genişletebilirsin.", "Nothing matches. Try widening the filter.")}</StateMessage>
        : (
          <>
            <p className="flex items-center gap-2 text-[15px] text-ink-2" role="status">
              <span className={`h-2.5 w-2.5 rounded-full ${live ? "bg-up" : "bg-ink-4"}`} aria-hidden />
              {live ? L("Canlı: yeni haber gelince en üste eklenir", "Live: new stories appear at the top") : L("Bağlanıyor", "Connecting")}
            </p>
            <ul className="space-y-3">{items.map((s) => <StoryRow key={s.id} story={s} />)}</ul>
          </>
        )}
      <p className="text-[15px] leading-6 text-ink-2">
        {L("Haberlere “yükseltir” ya da “düşürür” etiketi koymuyoruz: Mart–Mayıs 2026'da denedik, tutmadı. Burası bilgi için.", "We don't label stories bullish or bearish: we tried it in March–May 2026 and it didn't hold up. This page is for information.")}
      </p>
      <Details title={L("Haberler nereden geliyor, kim daha hızlı?", "Where does the news come from, and who is fastest?")}><Sources /></Details>
      {isAdmin && <Details title="İncelenen açık kaynak depolar"><RepoScorecard /></Details>}
    </div>
  );
}
