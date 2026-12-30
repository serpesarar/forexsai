"use client";

import { Check, Minus } from "lucide-react";
import { Figure, Figures, More, num, signed, symbolName, Tag, when } from "@/components/ai-ops/shared";
import { Panel } from "@/components/ui/PageShell";
import type { AntigravityInboxItem, BrainActivityEvent, BrainOverviewResponse } from "@/lib/api/secondBrain";

const ACTION: Record<string, { label: string; tone: string }> = {
  ALLOCATE: { label: "Devam", tone: "bg-up/15 text-up" },
  PAUSE_DANGER_ZONE: { label: "Durakladı", tone: "bg-down/15 text-down" },
  REDUCE_HALF: { label: "Küçülttü", tone: "bg-warn/15 text-warn" },
  HOLD: { label: "Bekliyor", tone: "bg-warn/15 text-warn" },
};
const REGIME: Record<string, string> = {
  TRANSITION: "yön değiştiriyor", STRONG_TREND_UP: "güçlü yükseliş", STRONG_TREND_DOWN: "güçlü düşüş",
  BEAR_TREND: "düşüş", BULL_TREND: "yükseliş", RANGE: "yatay", HIGH_VIX_STRESS: "gergin ve oynak", LOW_VOL_CHOP: "sakin ve yönsüz",
};
const GATES = [
  ["volume_150", "150 sonuçlanmış karar"],
  ["positive_ev", "Ortalama sonucu kazançta"],
  ["chronological_halves", "İlk ve son yarıda da tutarlı"],
  ["beats_or_matches_bot", "Karşılaştırma ölçüsünden kötü değil"],
  ["guardrails_verified", "Güvenlik kuralları doğrulandı"],
  ["explicit_user_live_opt_in", "Senin onayın"],
] as const;

export default function BrainToday({ data, activity, inbox }: {
  data: BrainOverviewResponse; activity: BrainActivityEvent[]; inbox: AntigravityInboxItem[];
}) {
  const sb = data.scoreboard;
  return (
    <div className="space-y-8">
      <ul className="grid gap-4 md:grid-cols-2">
        {data.directives.map((d) => {
          const a = ACTION[d.action] ?? { label: d.action, tone: "bg-overlay text-ink-2" };
          return (
            <li key={d.symbol} className="min-w-0 rounded-3xl bg-panel px-6 py-5">
              <div className="mb-3 flex items-center justify-between gap-3">
                <h2 className="font-display !text-[22px] !font-bold">{symbolName(d.symbol)}</h2>
                <Tag tone={a.tone}>{a.label}</Tag>
              </div>
              <p className="break-words text-[16px] leading-7">{d.reasoning}</p>
              <p className="mt-2 text-[15px] leading-6 text-ink-2">
                Piyasa durumu: {REGIME[d.regime] ?? d.regime}. Deneme büyüklüğü normalin {num(d.lot_multiplier, 2)} katı.
              </p>
              {d.active_strategies.length > 0 && (
                <More title={`Dayandığı ${d.active_strategies.length} kural`}>
                  <ul className="space-y-2 text-[15px] leading-6">
                    {d.active_strategies.map((s) => (
                      <li key={s.id} className="flex justify-between gap-3">
                        <span className="min-w-0 break-all">{s.label}</span>
                        <span className="shrink-0 text-ink-2">{s.status === "LIVE" ? "canlı" : "denemede"}{s.avg_r != null && `, ${signed(s.avg_r, 2)}R`}</span>
                      </li>
                    ))}
                  </ul>
                </More>
              )}
            </li>
          );
        })}
      </ul>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Canlıya geçmeye hazır mı?" note={sb.eligible_for_live ? "Bütün koşullar tamam." : `${sb.graduation_total} koşuldan ${sb.graduation_score} tanesi tamam. Şimdilik yalnız deneme yapıyor.`}>
          <div className="px-6 pb-6 pt-4">
            <ul className="mb-6 space-y-3">
              {GATES.map(([key, label]) => {
                const ok = sb.graduation_gates[key];
                return (
                  <li key={key} className={`flex items-center gap-3 text-[16px] ${ok ? "" : "text-ink-2"}`}>
                    {ok ? <Check size={20} className="shrink-0 text-up" aria-label="Tamam" /> : <Minus size={20} className="shrink-0" aria-label="Eksik" />}
                    {label}
                  </li>
                );
              })}
            </ul>
            <Figures>
              <Figure label="Karar" value={num(sb.total_decisions)} />
              <Figure label="Sonuçlanan" value={num(sb.resolved_decisions)} />
              <Figure label="Ortalama (R)" value={signed(sb.shadow_avg_r, 3)} />
              <Figure label="Karşılaştırma (R)" value={signed(sb.bot_baseline_avg_r, 3)} />
            </Figures>
          </div>
        </Panel>

        <Panel title="Dikkat ettikleri">
          <ul className="space-y-4 px-6 pb-6 pt-4">
            {data.alarms.length === 0 && <li className="text-[16px] text-ink-2">Şu an uyarı yok.</li>}
            {data.alarms.map((a, i) => (
              <li key={`${a.code}-${i}`}>
                <p className={`text-[15px] font-semibold ${a.severity === "critical" ? "text-down" : a.severity === "warning" ? "text-warn" : "text-ink-2"}`}>{a.symbol ? symbolName(a.symbol) : "Genel"}</p>
                <p className="break-words text-[16px] leading-7">{a.message}</p>
              </li>
            ))}
          </ul>
        </Panel>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Okunmayı bekleyen haberler" note={inbox.length ? undefined : "Bekleyen haber yok."}>
          <ul className="space-y-4 px-6 pb-6 pt-4">
            {inbox.slice(0, 6).map((e) => (
              <li key={e.id}>
                <p className="break-words text-[16px] leading-7">{e.headline.replace(/^\[[^\]]*\]\s*/, "")}</p>
                <p className="text-[15px] text-ink-2">{e.symbol ? symbolName(e.symbol) : "Genel"}, {when(e.created_at)}</p>
              </li>
            ))}
          </ul>
        </Panel>
        <Panel title="Son yaptıkları" note={activity.length ? undefined : "Henüz bir şey yok."}>
          <ul className="space-y-4 px-6 pb-6 pt-4">
            {activity.slice(0, 6).map((e) => (
              <li key={e.id}>
                <p className="break-words text-[16px] leading-7">{e.title}</p>
                <p className="text-[15px] text-ink-2">{e.symbol ? `${symbolName(e.symbol)}, ` : ""}{when(e.event_ts)}</p>
              </li>
            ))}
          </ul>
        </Panel>
      </div>
    </div>
  );
}
