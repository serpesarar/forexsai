"use client";

import { Figure, Figures, goodBad, More, num, signed, symbolName, when } from "@/components/ai-ops/shared";
import { StateMessage } from "@/components/ui/PageShell";
import type { LiveNewsPhaseItem, LiveTrackedNewsItem, NewsReactionItem } from "@/lib/api/secondBrain";

const PHASE: Record<string, string> = {
  BREAKING_STORY_WATCH: "Yeni haber var, izliyor",
  SHOCK_ABSORBING: "Haberin etkisi sürüyor",
  PRE_EVENT_CAUTION: "Önemli haber yaklaşıyor",
  NORMAL: "Sakin",
  QUIET: "Sakin",
};
const STEPS = [["5 dk", "ret_5m_bp"], ["15 dk", "ret_15m_bp"], ["1 saat", "ret_60m_bp"], ["4 saat", "ret_240m_bp"]] as const;
const percent = (rate: number | null | undefined) => (rate == null ? "—" : `%${num(rate * 100, 1)}`);
const minutes = (n: number | null | undefined) => (n == null ? "—" : `${num(n)} dk`);

export default function BrainNews({ phases, tracked, profiles }: {
  phases: LiveNewsPhaseItem[]; tracked: LiveTrackedNewsItem[]; profiles: NewsReactionItem[];
}) {
  return (
    <div className="space-y-10">
      <ul className="grid gap-4 md:grid-cols-2">
        {phases.map((p) => (
          <li key={p.symbol} className="min-w-0 rounded-3xl bg-panel px-6 py-5">
            <h2 className="font-display !text-[20px] !font-bold">{symbolName(p.symbol)}</h2>
            <p className="mb-2 text-[15px] text-ink-2">{PHASE[p.phase] ?? p.phase}</p>
            <p className="text-[16px] leading-7 [overflow-wrap:anywhere]">{p.advice}</p>
            {p.expected_t50_min != null && p.expected_t80_min != null && (
              <p className="mt-2 text-[15px] leading-6 text-ink-2">Benzer haberlerde hareketin yarısı {num(p.expected_t50_min)} dakikada, çoğu {num(p.expected_t80_min)} dakikada oluyor.</p>
            )}
          </li>
        ))}
      </ul>

      <section>
        <h2 className="mb-1 font-display !text-[26px] !font-bold">Haberden sonra fiyat ne yaptı?</h2>
        <p className="mb-4 text-[16px] leading-7 text-ink-2">Haber geldikten sonraki değişim, yüzde olarak.</p>
        {tracked.length === 0 ? <StateMessage>Şu an izlenen haber yok.</StateMessage> : (
          <ul className="space-y-3">
            {tracked.slice(0, 20).map((t) => (
              <li key={t.id} className="rounded-3xl bg-panel px-6 py-5">
                <p className="text-[16px] leading-7 [overflow-wrap:anywhere]">{t.headline}</p>
                <p className="mb-4 text-[15px] text-ink-2">{symbolName(t.symbol)}, {when(t.seen_at)}</p>
                <Figures>
                  {STEPS.map(([label, key]) => {
                    const v = t[key];
                    return <Figure key={key} label={label} value={v == null ? "Bekliyor" : `%${signed(v / 100, 2)}`} tone={v == null ? "text-ink-2" : goodBad(v)} />;
                  })}
                </Figures>
              </li>
            ))}
          </ul>
        )}
      </section>

      {profiles.length > 0 && (
        <section>
          <h2 className="mb-4 font-display !text-[26px] !font-bold">Haber türlerine göre alışkanlıklar</h2>
          <ul className="space-y-3">
            {profiles.map((p) => (
              <li key={p.id} className="rounded-3xl bg-panel px-6 py-5">
                <h3 className="mb-3 font-display !text-[19px] !font-bold [overflow-wrap:anywhere]">{symbolName(p.symbol)}: {p.event_type}</h3>
                <Figures>
                  <Figure label="Hareketin yarısı" value={minutes(p.t50_median_min)} />
                  <Figure label="Hareketin çoğu" value={minutes(p.t80_median_min)} />
                  <Figure label="1 saat aynı yönde" value={percent(p.continuation_60m_rate)} note={`Rastgele ${percent(p.placebo_cont_60m_rate)}`} />
                  <Figure label="İncelenen haber" value={num(p.sample_n)} />
                </Figures>
                <More title="Ayrıntı">
                  <p className="text-[15px] leading-6 text-ink-2 [overflow-wrap:anywhere]">
                    VIX aralığı {p.vix_bucket}. Oynaklık {minutes(p.vol_halflife_min)} içinde yarıya iniyor. Bir saatlik ortalama değişim %{p.drift_60m_bp == null ? "—" : signed(p.drift_60m_bp / 100, 2)}. Kanıt notu {p.evidence_class}. {p.signature}
                  </p>
                </More>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
