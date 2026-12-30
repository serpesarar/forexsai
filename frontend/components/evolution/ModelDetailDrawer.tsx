"use client";

/**
 * Model Detay Çekmecesi — performans panosunda bir modele tıklayınca açılır.
 * Sembol bazlı WR kırılımı + BUY/SELL yön ayrımı + son sinyaller.
 * Veri: /api/learning/model-symbol-breakdown (accuracy-by-model ile aynı
 * classify_signal kuralları — iki görünüm asla çelişmez).
 */

import { AnimatePresence, motion } from "framer-motion";
import { ArrowDownRight, ArrowUpRight, Clock, X } from "lucide-react";

import { useModelDetail } from "@/lib/api/evolution";
import { Sheet } from "@/components/ui/Sheet";
import { Badge, ProgressBar, Ring, Skeleton, cx, modelColor, timeAgo } from "./ui";

function wrColor(pct: number | null): string {
  if (pct === null) return "#929EB4";
  if (pct >= 55) return "#34D399";
  if (pct >= 45) return "#FBBF24";
  return "#F87171";
}

const OUTCOME_LABEL: Record<string, { text: string; tone: "green" | "red" | "slate" | "amber" }> = {
  completed: { text: "kazandı", tone: "green" },
  stopped: { text: "kaybetti", tone: "red" },
  flip_closed: { text: "flip (nötr)", tone: "amber" },
  expired: { text: "süresi doldu", tone: "slate" },
};

export default function ModelDetailDrawer({
  strategy,
  days,
  onClose,
}: {
  strategy: string;
  days: number;
  onClose: () => void;
}) {
  const { data, isLoading, isError } = useModelDetail(strategy, days);
  const color = modelColor(strategy);
  const symbols = Object.entries(data?.by_symbol ?? {}).sort((a, b) => b[1].total - a[1].total);

  return (
    <Sheet onClose={onClose} title={strategy} badge={<Badge>{`${days} gün`}</Badge>}>

        <div className="overflow-y-auto px-5 py-4">
          {isError && (
            <p className="rounded-xl bg-down/[0.06] p-3 text-center text-[14px] text-down">
              Detay yüklenemedi — backend çalışıyor mu?
            </p>
          )}
          {isLoading && (
            <div className="space-y-3">
              <Skeleton className="h-24 w-full" />
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-3/4" />
            </div>
          )}

          {data && (
            <>
              {/* Özet şerit */}
              <div className="mb-5 flex items-center gap-5">
                <Ring pct={data.win_rate ?? 0} color={wrColor(data.win_rate)} size={96} stroke={8}>
                  <span className="text-2xl font-bold tabular-nums text-ink">
                    {data.win_rate !== null ? `%${Math.round(data.win_rate)}` : "—"}
                  </span>
                </Ring>
                <div className="grid flex-1 grid-cols-2 gap-x-6 gap-y-1.5 text-[14px] sm:grid-cols-4">
                  <div><span className="block text-lg font-bold tabular-nums text-up">{data.wins}</span><span className="text-ink-2">kazanç</span></div>
                  <div><span className="block text-lg font-bold tabular-nums text-down">{data.losses}</span><span className="text-ink-2">kayıp</span></div>
                  <div><span className="block text-lg font-bold tabular-nums text-warn">{data.flips}</span><span className="text-ink-2">flip (nötr)</span></div>
                  <div><span className="block text-lg font-bold tabular-nums text-ink-2">{data.expired}</span><span className="text-ink-2">süresi doldu</span></div>
                </div>
              </div>

              {data.total === 0 && (
                <p className="rounded-xl border border-dashed border-line/10 p-4 text-center text-[14px] text-ink-2">
                  Bu pencerede sinyal yok — gün aralığını genişletmeyi dene.
                </p>
              )}

              {/* Sembol kırılımı */}
              {symbols.length > 0 && (
                <div className="space-y-3">
                  <h4 className="text-[15px] font-semibold text-ink-2">Sembol kırılımı</h4>
                  {symbols.map(([sym, s], i) => (
                    <motion.div
                      key={sym}
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: i * 0.05 }}
                      className="rounded-2xl bg-raised p-3.5"
                    >
                      <div className="mb-2 flex items-baseline justify-between">
                        <span className="text-[15px] font-semibold text-ink">{sym}</span>
                        <span className="text-[14px] tabular-nums text-ink-2">
                          <span className="text-[16px] font-bold" style={{ color: wrColor(s.win_rate) }}>
                            {s.win_rate !== null ? `%${Math.round(s.win_rate)}` : "—"}
                          </span>{" "}
                          · {s.total} sinyal
                        </span>
                      </div>
                      <ProgressBar pct={s.win_rate ?? 0} color={wrColor(s.win_rate)} />
                      <div className="mt-2.5 flex flex-wrap gap-1.5">
                        {Object.entries(s.by_direction)
                          .sort((a, b) => b[1].total - a[1].total)
                          .map(([dir, d]) => (
                            <span
                              key={dir}
                              className={cx(
                                "inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[15px] font-medium ring-1",
                                dir === "BUY"
                                  ? "bg-up/10 text-up ring-up/20"
                                  : dir === "SELL"
                                    ? "bg-down/10 text-down ring-down/20"
                                    : "bg-raised text-ink-2 ring-white/10"
                              )}
                            >
                              {dir === "BUY" ? <ArrowUpRight size={11} /> : dir === "SELL" ? <ArrowDownRight size={11} /> : null}
                              {dir} {d.win_rate !== null ? `%${Math.round(d.win_rate)}` : "—"} ({d.wins}K/{d.losses}Z)
                            </span>
                          ))}
                        {s.flips > 0 && <Badge tone="amber">{s.flips} flip</Badge>}
                        {s.expired > 0 && <Badge tone="slate">{s.expired} süresi doldu</Badge>}
                      </div>
                    </motion.div>
                  ))}
                </div>
              )}

              {/* Son sinyaller */}
              {data.recent.length > 0 && (
                <div className="mt-5">
                  <h4 className="mb-2 flex items-center gap-1.5 text-[15px] font-semibold text-ink-2">
                    <Clock size={11} /> Son sinyaller
                  </h4>
                  <div className="space-y-0.5">
                    {data.recent.map((r, i) => {
                      const o = OUTCOME_LABEL[r.outcome] ?? { text: r.outcome, tone: "slate" as const };
                      return (
                        <div key={i} className="flex items-center justify-between rounded-lg px-2.5 py-1.5 text-[15px] odd:bg-raised">
                          <span className="flex items-center gap-2 text-ink-2">
                            <span className={cx("font-semibold", r.direction === "BUY" ? "text-up" : "text-down")}>
                              {r.direction}
                            </span>
                            {r.symbol}
                          </span>
                          <span className="flex items-center gap-2.5 text-ink-2">
                            {r.profit_pips !== null && (
                              <span className={cx("tabular-nums", r.profit_pips >= 0 ? "text-up" : "text-down")}>
                                {r.profit_pips >= 0 ? "+" : ""}{r.profit_pips} pip
                              </span>
                            )}
                            <Badge tone={o.tone}>{o.text}</Badge>
                            {timeAgo(r.created_at)}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
    </Sheet>
  );
}
