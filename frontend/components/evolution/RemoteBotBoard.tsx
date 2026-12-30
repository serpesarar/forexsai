"use client";

/**
 * Canlı bot ne yapıyor? — MT5 kutusunun panelden görünümü ve uzaktan kumandası.
 * Evrim Ajanı köprüsü: kalp atışı, gerçek işlem performansı, decider karnesi,
 * ders gönderme / git pull / güvenli yeniden başlatma.
 */

import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Bot,
  ChevronLeft,
  ChevronRight,
  GitPullRequest,
  Loader2,
  MessagesSquare,
  MonitorSmartphone,
  Power,
  Sparkles,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";

import {
  type BotDay,
  type BotDirection,
  type DeciderDay,
  type DeciderDecision,
  type DeciderDirection,
  type RemoteCommandSummary,
  TRADE_STALE_HOURS,
  useBotPerformance,
  useBotSymbolHistory,
  useBotVsDecider,
  useDeciderBreakdown,
  useDeciderStats,
  useDeciderSymbolHistory,
  useRemoteCommand,
  useRemoteStatus,
} from "@/lib/api/evolution";
import BotTradeLog from "./BotTradeLog";
import CsvExportBar from "./CsvExportBar";
import DeciderTradeLog from "./DeciderTradeLog";
import { emitOpenRun } from "./events";
import { Sheet } from "@/components/ui/Sheet";
import { toast } from "./toast";
import { Badge, GlassCard, ProgressBar, PulseDot, Ring, Section, Skeleton, cx, stagger, timeAgo } from "./ui";

const KIND_LABELS: Record<string, string> = {
  run_analysis: "analiz",
  sync_lessons: "ders senkronu",
  git_pull: "git pull",
  restart_bot: "bot restart",
};

function wrColor(pct: number | null): string {
  if (pct === null) return "#929EB4";
  if (pct >= 55) return "#34D399";
  if (pct >= 45) return "#FBBF24";
  return "#F87171";
}

function CommandRow({ cmd }: { cmd: RemoteCommandSummary }) {
  const tone =
    cmd.status === "done" ? "green" : cmd.status === "failed" || cmd.status === "timeout" ? "red" : "blue";
  return (
    <button
      onClick={() => emitOpenRun(`cmd_${cmd.id}`)}
      className="flex w-full items-center justify-between gap-2 rounded-xl px-3 py-2 min-h-[44px] text-left text-[14px] transition hover:bg-raised"
      title="Çıktıyı aç"
    >
      <span className="min-w-0 truncate text-ink-2">
        {cmd.analysis_name ?? KIND_LABELS[cmd.kind] ?? cmd.kind}
      </span>
      <span className="flex shrink-0 items-center gap-2 text-ink-2">
        {cmd.requested_by === "scheduler" && <Badge tone="purple">haftalık</Badge>}
        <Badge tone={tone}>{cmd.status === "pending" ? "kuyrukta" : cmd.status === "running" ? "çalışıyor" : cmd.status === "done" ? "bitti" : cmd.status}</Badge>
        {timeAgo(cmd.created_at)}
      </span>
    </button>
  );
}

// ── Sembol derinlemesine geçmiş (gün × yön) ────────────────────────────────

const shortSym = (s: string) => s.replace(".INDX", "").replace(".FOREX", "");

function rColor(v: number | null): string {
  if (v === null || Math.abs(v) < 0.005) return "#929EB4";
  return v > 0 ? "#34D399" : "#F87171";
}

function fmtR(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined) return "—";
  return `${v >= 0 ? "+" : ""}${v.toFixed(digits)}R`;
}

function dayLabel(day: string): string {
  const d = new Date(`${day}T00:00:00Z`);
  if (Number.isNaN(d.getTime())) return day;
  return new Intl.DateTimeFormat("tr-TR", {
    day: "2-digit", month: "short", weekday: "short", timeZone: "UTC",
  }).format(d);
}

/** Sıfır merkezli R çubuğu — kazanç sağa yeşil, kayıp sola kırmızı. */
function RBar({ value, max }: { value: number; max: number }) {
  const span = Math.max(0.5, max);
  const pct = Math.min(50, (Math.abs(value) / span) * 50);
  const pos = value >= 0;
  return (
    <div className="relative h-2 w-full overflow-hidden rounded-full bg-raised">
      <div className="absolute inset-y-0 left-1/2 w-px bg-white/15" />
      <motion.div
        initial={{ width: 0 }}
        animate={{ width: `${pct}%` }}
        transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
        className={cx("absolute inset-y-0 rounded-full", pos ? "left-1/2" : "right-1/2")}
        style={{ background: rColor(value) }}
      />
    </div>
  );
}

/** Günlere göre tablo — her satır bir işlem günü, yön kırılımıyla. */
function DayBreakdown({ days: rows }: { days: DeciderDay[] }) {
  const active = rows.filter((d) => d.opens > 0 || d.waits > 0);
  const maxAbs = Math.max(0.5, ...active.map((d) => Math.abs(d.net_r)));
  if (active.length === 0) {
    return <p className="py-6 text-center text-[14px] text-ink-2">Bu pencerede karar yok.</p>;
  }
  return (
    <div className="space-y-1">
      <div className="grid grid-cols-[72px_40px_52px_1fr] gap-1.5 px-2 pb-1 text-[14px] text-ink-2 sm:grid-cols-[92px_58px_60px_1fr] sm:gap-2">
        <span>gün</span><span className="text-right">işlem</span><span className="text-right">isabet</span><span>net R · yön</span>
      </div>
      {active.map((d, i) => (
        <motion.div
          key={d.day}
          initial={{ opacity: 0, x: -6 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: Math.min(i * 0.02, 0.3) }}
          className="grid grid-cols-[72px_40px_52px_1fr] items-center gap-1.5 rounded-xl px-2 py-1.5 text-[15px] odd:bg-raised sm:grid-cols-[92px_58px_60px_1fr] sm:gap-2"
        >
          <span className="tabular-nums text-ink-2">{dayLabel(d.day)}</span>
          <span className="text-right tabular-nums text-ink-2">
            {d.opens > 0 && d.opens}
            {d.waits > 0 && <span className="text-ink-2">{d.opens > 0 ? " /" : ""}{d.waits}b</span>}
          </span>
          <span className="text-right font-semibold tabular-nums" style={{ color: wrColor(d.win_rate) }}>
            {d.win_rate !== null ? `%${Math.round(d.win_rate)}` : "—"}
          </span>
          <div className="flex items-center gap-2">
            <span className="w-11 shrink-0 text-right font-semibold tabular-nums sm:w-14" style={{ color: rColor(d.net_r) }}>
              {d.resolved > 0 ? fmtR(d.net_r, 1) : "—"}
            </span>
            {/* Dar ekranda çubuk yerini yön rozetlerine bırakır */}
            <div className="hidden min-w-0 flex-1 sm:block"><RBar value={d.net_r} max={maxAbs} /></div>
            <span className="flex shrink-0 gap-1">
              {d.BUY.opens > 0 && (
                <span className="rounded px-1 py-px text-[14px] font-medium text-up ring-1 ring-up/25"
                  title={`BUY ${d.BUY.opens} işlem · ${fmtR(d.BUY.net_r)}`}>
                  A{d.BUY.opens}
                </span>
              )}
              {d.SELL.opens > 0 && (
                <span className="rounded px-1 py-px text-[14px] font-medium text-down ring-1 ring-down/25"
                  title={`SELL ${d.SELL.opens} işlem · ${fmtR(d.SELL.net_r)}`}>
                  S{d.SELL.opens}
                </span>
              )}
            </span>
          </div>
        </motion.div>
      ))}
      <p className="px-2 pt-2 text-[14px] leading-relaxed text-ink-2">
        Gün = UTC takvim günü. "işlem" sütununda <span className="text-ink-2">3/12b</span> = 3 işlem kararı,
        12 bekle. A/S rozetleri o günkü BUY/SELL işlem sayısı (üzerine gel → net R).
      </p>
    </div>
  );
}

/** Yöne göre kart — BUY ve SELL ayrı: isabet, net R, seans ve saat kırılımı. */
function DirectionCard({ dir, d, breakeven }: { dir: string; d: DeciderDirection; breakeven: number | null }) {
  const buy = dir === "BUY";
  const sessions = Object.entries(d.by_session).slice(0, 5);
  const maxHourOpens = Math.max(1, ...d.by_hour.map((h) => h.opens));
  const beats = breakeven !== null && d.win_rate !== null && d.win_rate >= breakeven;
  return (
    <div className={cx("rounded-2xl border p-3.5", buy ? "border-up/20 bg-up/[0.03]" : "border-down/20 bg-down/[0.03]")}>
      <div className="flex items-center justify-between">
        <span className={cx("text-[15px] font-semibold", buy ? "text-up" : "text-down")}>
          {dir} <span className="text-ink-2">· {d.opens} işlem</span>
        </span>
        <span className="text-right">
          <span className="text-base font-bold tabular-nums" style={{ color: wrColor(d.win_rate) }}>
            {d.win_rate !== null ? `%${Math.round(d.win_rate)}` : "—"}
          </span>
          <span className="ml-2 text-[16px] font-bold tabular-nums" style={{ color: rColor(d.net_r) }}>{fmtR(d.net_r, 1)}</span>
        </span>
      </div>

      {/* İsabet çubuğu + başabaş çizgisi: çizginin solu net kayıp demek */}
      <div className="relative mt-2">
        <ProgressBar pct={d.win_rate ?? 0} color={wrColor(d.win_rate)} />
        {breakeven !== null && (
          <div
            className="absolute -top-0.5 h-3.5 w-px bg-white/70"
            style={{ left: `${Math.min(100, breakeven)}%` }}
            title={`başabaş %${breakeven}`}
          />
        )}
      </div>
      <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[14px] text-ink-2">
        <span>işlem başı <span className="font-semibold" style={{ color: rColor(d.avg_r) }}>{fmtR(d.avg_r, 3)}</span></span>
        <span>{d.wins}K / {d.losses}Z{d.pending > 0 ? ` / ${d.pending} bekliyor` : ""}</span>
        {d.avg_size !== null && <span>ort. boyut {d.avg_size}</span>}
        <span className={beats ? "text-up" : "text-warn"}>
          {beats ? "başabaşın üstünde" : "başabaşın altında"}
        </span>
      </div>

      {sessions.length > 0 && (
        <div className="mt-3">
          <h5 className="mb-1 text-[14px] text-ink-2">seans</h5>
          <div className="space-y-1">
            {sessions.map(([name, s]) => (
              <div key={name} className="grid grid-cols-[76px_40px_56px_1fr] items-center gap-2 text-[14px]">
                <span className="text-ink-2">{name}</span>
                <span className="text-right tabular-nums text-ink-2">{s.opens}</span>
                <span className="text-right font-semibold tabular-nums" style={{ color: wrColor(s.win_rate) }}>
                  {s.win_rate !== null ? `%${Math.round(s.win_rate)}` : "—"}
                </span>
                <span className="text-right font-semibold tabular-nums" style={{ color: rColor(s.net_r) }}>{fmtR(s.net_r, 1)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {d.by_hour.length > 0 && (
        <div className="mt-3">
          <h5 className="mb-1 text-[14px] text-ink-2">saat (UTC) — yükseklik işlem sayısı, renk net R</h5>
          <div className="flex h-12 items-end gap-px">
            {Array.from({ length: 24 }, (_, h) => {
              const b = d.by_hour.find((x) => x.hour === h);
              if (!b) return <div key={h} className="h-px flex-1 bg-raised" />;
              return (
                <div
                  key={h}
                  className="flex-1 rounded-t-sm"
                  style={{
                    height: `${Math.max(8, (b.opens / maxHourOpens) * 100)}%`,
                    background: rColor(b.net_r),
                    opacity: 0.85,
                  }}
                  title={`${String(h).padStart(2, "0")}:00 UTC · ${b.opens} işlem · ${b.win_rate !== null ? `%${Math.round(b.win_rate)}` : "—"} · ${fmtR(b.net_r, 1)}`}
                />
              );
            })}
          </div>
          <div className="mt-0.5 flex justify-between text-[14px] text-ink-2"><span>00</span><span>06</span><span>12</span><span>18</span><span>23</span></div>
        </div>
      )}

      {d.missed.n > 0 && (
        <p className="mt-2.5 rounded-lg bg-raised px-2 py-1.5 text-[14px] leading-snug text-ink-2">
          Bu yönde <span className="font-semibold text-ink-2">{d.missed.n}</span> kez beklendi
          ({d.missed.wins} tanesi kazanacaktı) — vazgeçilen{" "}
          <span className="font-semibold" style={{ color: rColor(d.missed.r) }}>{fmtR(d.missed.r, 1)}</span>.
          Negatifse temkin doğruydu, pozitifse kazananlar kaçırılmış.
        </p>
      )}
    </div>
  );
}

function SymbolHistoryView({ symbol, days }: { symbol: string; days: number }) {
  const { data, isLoading } = useDeciderSymbolHistory(symbol, days);
  const [tab, setTab] = useState<"day" | "dir" | "list">("list");
  if (isLoading || !data) return <Skeleton className="h-56 w-full" />;
  const s = data.summary;
  const dirs = ["BUY", "SELL"].filter((d) => data.by_direction[d]);
  return (
    <div>
      {/* Özet şeridi — WR tek başına yanıltıcı olduğu için net R hep yanında */}
      <div className="mb-3 flex flex-wrap items-center gap-3 rounded-2xl bg-raised p-3">
        <Ring pct={s.win_rate ?? 0} color={wrColor(s.win_rate)} size={68} stroke={6}>
          <span className="text-base font-bold tabular-nums text-ink">
            {s.win_rate !== null ? `%${Math.round(s.win_rate)}` : "—"}
          </span>
        </Ring>
        <div className="min-w-0 flex-1 space-y-1 text-[15px] leading-relaxed text-ink-2">
          <div>
            <span className="text-lg font-bold tabular-nums" style={{ color: rColor(s.net_r) }}>{fmtR(s.net_r, 1)}</span>
            <span className="ml-1.5 text-ink-2">net · işlem başı {fmtR(s.avg_r, 3)}</span>
          </div>
          <div>
            <span className="font-semibold text-ink">{s.opens}</span> işlem kararı ({s.resolved} sonuçlandı)
            {s.pending > 0 && <span className="text-ink-2"> · {s.pending} bekliyor</span>}
            {" · "}<span className="font-semibold text-ink-2">{s.waits}</span> bekle
          </div>
          {s.breakeven_wr !== null && (
            <div className={s.above_breakeven ? "text-up" : "text-warn"}>
              başabaş isabet %{s.breakeven_wr} (RR {s.rr_typical}) — {s.above_breakeven ? "üstünde, kâr tarafı" : "altında, isabet yüksek görünse de net kayıp"}
            </div>
          )}
          <div className="text-ink-2">
            {s.active_days} işlem günü
            {s.best_day && <> · en iyi <span className="text-up">{dayLabel(s.best_day.day)} {fmtR(s.best_day.net_r, 1)}</span></>}
            {s.worst_day && <> · en kötü <span className="text-down">{dayLabel(s.worst_day.day)} {fmtR(s.worst_day.net_r, 1)}</span></>}
          </div>
          <div className="text-ink-2">
            beklenen kararların karşı-olgusu (vazgeçilen):{" "}
            <span className="font-semibold" style={{ color: rColor(s.foregone_r) }}>{fmtR(s.foregone_r, 1)}</span>
            <span className="text-ink-2"> · {s.missed_wins} kaçan kazanan</span>
          </div>
        </div>
      </div>

      <div className="mb-3 flex gap-1.5">
        {([["day", "Günlere göre"], ["dir", "Yöne göre"], ["list", "İşlemler"]] as const).map(([k, label]) => (
          <button
            key={k}
            onClick={() => setTab(k)}
            className={cx(
              "min-h-[44px] rounded-full px-4 text-[15px] font-medium transition",
              tab === k ? "bg-info/20 text-info ring-1 ring-info/30" : "text-ink-2 hover:text-ink-2",
            )}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "day" && <DayBreakdown days={data.by_day} />}
      {tab === "dir" && (
        dirs.length === 0 ? (
          <p className="py-6 text-center text-[14px] text-ink-2">Bu pencerede işlem kararı yok.</p>
        ) : (
          <div className="space-y-3">
            {dirs.map((d) => (
              <DirectionCard key={d} dir={d} d={data.by_direction[d]} breakeven={s.breakeven_wr} />
            ))}
          </div>
        )
      )}
      {tab === "list" && <DeciderTradeLog decisions={data.decisions} />}
    </div>
  );
}

/** Decider yüzdesine tıkla → sembol × yön kırılımı; sembole tıkla → gün/yön geçmişi. */
function DeciderDetailSheet({ days, onClose }: { days: number; onClose: () => void }) {
  const { data, isLoading } = useDeciderBreakdown(days);
  const [drill, setDrill] = useState<string | null>(null);
  const symbols = Object.entries(data?.by_symbol ?? {}).sort((a, b) => b[1].opens - a[1].opens);
  return (
    <Sheet
      onClose={onClose}
      badge={<Badge>{`${days} gün`}</Badge>}
      title={drill ? (
        <>
          <button type="button" onClick={() => setDrill(null)} aria-label="Piyasa listesine dön" className="-ml-2 flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-ink-2 hover:bg-raised hover:text-ink"><ChevronLeft size={20} aria-hidden /></button>
          {shortSym(drill)}
        </>
      ) : "Claude ne kadar tutturdu?"}
    >
        <div className="overflow-y-auto px-5 py-4">
          {drill && <SymbolHistoryView symbol={drill} days={days} />}
          {!drill && isLoading && <Skeleton className="h-32 w-full" />}
          {!drill && symbols.length > 0 && (
            <div className="space-y-3">
              {symbols.map(([sym, s], i) => (
                <motion.button
                  key={sym}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.05 }}
                  onClick={() => setDrill(sym)}
                  title="Günlere göre ve yön bazlı geçmişi aç"
                  className="w-full rounded-2xl bg-raised p-3.5 text-left transition hover:border-info/30 hover:bg-raised"
                >
                  <div className="mb-2 flex items-baseline justify-between">
                    <span className="flex items-center gap-1.5 text-[15px] font-semibold text-ink">
                      {shortSym(sym)}
                      <ChevronRight size={13} className="text-ink-2" />
                    </span>
                    <span className="text-[14px] tabular-nums text-ink-2">
                      <span className="text-[16px] font-bold" style={{ color: wrColor(s.win_rate) }}>
                        {s.win_rate !== null ? `%${Math.round(s.win_rate)}` : "—"}
                      </span>{" "}
                      · {s.opens} işlem kararı
                    </span>
                  </div>
                  <ProgressBar pct={s.win_rate ?? 0} color={wrColor(s.win_rate)} />
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {Object.entries(s.by_direction)
                      .sort((a, b) => b[1].n - a[1].n)
                      .map(([dir, d]) => (
                        <Badge key={dir} tone={dir === "BUY" ? "green" : dir === "SELL" ? "red" : "slate"}>
                          {dir} {d.win_rate !== null ? `%${Math.round(d.win_rate)}` : "—"} ({d.wins}K/{d.losses}Z)
                        </Badge>
                      ))}
                    <Badge tone="slate">{s.waits} bekle</Badge>
                    {s.open_pending > 0 && <Badge tone="blue">{s.open_pending} sonuç bekliyor</Badge>}
                  </div>
                </motion.button>
              ))}
            </div>
          )}
          {!drill && (data?.recent?.length ?? 0) > 0 && (
            <div className="mt-5">
              <h4 className="mb-2 text-[15px] font-semibold text-ink-2">
                Son kararlar ve nedenleri
              </h4>
              <div className="space-y-1.5">
                {data!.recent.filter((r) => r.direction !== "?").slice(0, 10).map((r, i) => (
                  <div key={i} className="rounded-xl px-2.5 py-1.5 text-[15px] odd:bg-raised">
                    <div className="flex items-center justify-between">
                      <span className="flex items-center gap-2 text-ink-2">
                        <span className={cx("font-semibold", r.direction === "BUY" ? "text-up" : "text-down")}>
                          {r.direction}
                        </span>
                        {r.symbol.replace(".INDX", "").replace(".FOREX", "")}
                      </span>
                      <span className="flex items-center gap-2 text-ink-2">
                        {r.outcome && (
                          <Badge tone={r.outcome === "WIN" ? "green" : "red"}>
                            {r.outcome === "WIN" ? "kazandı" : "kaybetti"}
                          </Badge>
                        )}
                        {timeAgo(r.ts)}
                      </span>
                    </div>
                    {r.reason && <p className="mt-1 leading-snug text-ink-2">{r.reason}</p>}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
    </Sheet>
  );
}

const PAIR_CATEGORY: Record<string, { label: string; tone: "green" | "red" | "amber" | "blue" | "slate" }> = {
  agree: { label: "aynı yön", tone: "blue" },
  conflict: { label: "zıt yön", tone: "amber" },
  decider_korudu: { label: "Claude korudu", tone: "green" },
  decider_kacirdi: { label: "Claude kaçırdı", tone: "red" },
};

/** Bot ↔ Decider diyaloğu — yakın-zaman kıyası + karşılıklı dersler. */
function BotVsDeciderCard({ days }: { days: number }) {
  const { data } = useBotVsDecider(days);
  if (!data) return null;
  const s = data.stats;
  const total = s.agree_n + s.conflict_n + s.decider_korudu + s.decider_kacirdi;
  return (
    <GlassCard className="mt-5">
      <h3 className="mb-1 flex items-center gap-2 text-[16px] font-semibold text-ink-2">
        <MessagesSquare size={15} className="text-info" /> Bot ile Claude aynı mı düşünüyor?
        <span className="text-[14px] font-normal text-ink-2">
          aynı sembol, ±{data.window_hours} saat penceresi · son {days} gün
        </span>
      </h3>
      {total === 0 && s.bot_kacirdi + s.bot_korundu === 0 ? (
        <p className="rounded-xl border border-dashed border-line/10 p-4 text-center text-[14px] text-ink-2">
          Örtüşen işlem penceresi henüz yok — iki sistem veri ürettikçe kıyas burada belirecek.
        </p>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {/* Sol: sayılar */}
          <div className="space-y-2 text-[14px]">
            <div className="grid grid-cols-2 gap-2">
              <div className="rounded-xl bg-info/[0.05] p-2.5">
                <span className="block text-lg font-bold tabular-nums text-info">{s.agree_n}</span>
                <span className="text-ink-2">aynı yönde açtılar</span>
                <span className="block text-[14px] text-ink-2">bot {s.agree_bot_win}K · decider {s.agree_decider_win}K</span>
              </div>
              <div className="rounded-xl bg-warn/[0.05] p-2.5">
                <span className="block text-lg font-bold tabular-nums text-warn">{s.conflict_n}</span>
                <span className="text-ink-2">zıt yönde açtılar</span>
                <span className="block text-[14px] text-ink-2">bot {s.conflict_bot_win} · decider {s.conflict_decider_win} haklı</span>
              </div>
              <div className="rounded-xl bg-up/[0.05] p-2.5">
                <span className="block text-lg font-bold tabular-nums text-up">{s.decider_korudu}</span>
                <span className="text-ink-2">Claude bekle dedi, bot kaybetti</span>
                <span className="block text-[14px] text-ink-2">Beklemek doğruydu</span>
              </div>
              <div className="rounded-xl bg-down/[0.05] p-2.5">
                <span className="block text-lg font-bold tabular-nums text-down">{s.decider_kacirdi}</span>
                <span className="text-ink-2">Claude bekle dedi, bot kazandı</span>
                <span className="block text-[14px] text-ink-2">Fazla temkinliydi</span>
              </div>
            </div>
            <div className="flex gap-2">
              <div className="flex-1 rounded-xl bg-raised p-2.5">
                <span className="block text-base font-bold tabular-nums text-ink">{s.bot_kacirdi}</span>
                <span className="text-[14px] text-ink-2">Claude tek başına kazandı</span>
              </div>
              <div className="flex-1 rounded-xl bg-raised p-2.5">
                <span className="block text-base font-bold tabular-nums text-ink">{s.bot_korundu}</span>
                <span className="text-[14px] text-ink-2">Claude tek başına kaybetti</span>
              </div>
            </div>
          </div>

          {/* Sağ: karşılıklı dersler */}
          <div>
            <h4 className="mb-2 text-[15px] font-semibold text-ink-2">
              Birbirlerinden öğrenebilecekleri
            </h4>
            <div className="space-y-2">
              {data.lessons.map((l, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, x: 10 }}
                  whileInView={{ opacity: 1, x: 0 }}
                  viewport={{ once: true }}
                  transition={{ delay: i * 0.08 }}
                  className={cx(
                    "rounded-2xl border p-3 text-[15px] leading-relaxed",
                    l.to === "bot"
                      ? "border-warn/15 bg-warn/[0.05] text-warn"
                      : l.to === "decider"
                        ? "border-info/15 bg-info/[0.05] text-info"
                        : "border-info/15 bg-info/[0.05] text-info"
                  )}
                >
                  <span className="mb-0.5 block text-[14px] font-bold opacity-70">
                    {l.to === "bot" ? "Bot için" : l.to === "decider" ? "Claude için" : "İkisi için"}
                  </span>
                  {l.text}
                </motion.div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Aynı anda ne dediler? */}
      {(data.recent_pairs?.length ?? 0) > 0 && (
        <div className="mt-4">
          <h4 className="mb-1.5 text-[15px] font-semibold text-ink-2">Aynı anda ne dediler?</h4>
          <div className="space-y-0.5">
            {data.recent_pairs.slice(0, 8).map((p, i) => {
              const cat = PAIR_CATEGORY[p.category] ?? { label: p.category, tone: "slate" as const };
              return (
                <div key={i} className="flex items-center justify-between rounded-lg px-2.5 py-1.5 text-[15px] odd:bg-raised">
                  <span className="flex min-w-0 items-center gap-2 text-ink-2">
                    <span className="shrink-0 font-medium">{p.symbol.replace(".INDX", "").replace(".FOREX", "")}</span>
                    <span className={cx("shrink-0", (p.bot_net ?? 0) >= 0 ? "text-up" : "text-down")}>
                      bot {p.bot_direction} {p.bot_net >= 0 ? "+" : ""}{p.bot_net}$
                    </span>
                    <span className="truncate text-ink-2">
                      decider {p.decider_action === "WAIT" ? "bekledi" : `${p.decider_direction ?? ""} ${p.decider_outcome === "WIN" ? "kazandı" : p.decider_outcome === "LOSS" ? "kaybetti" : ""}`}
                    </span>
                  </span>
                  <span className="flex shrink-0 items-center gap-2 text-ink-2">
                    <Badge tone={cat.tone}>{cat.label}</Badge>
                    {timeAgo(p.time)}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </GlassCard>
  );
}

/** Sembole tıkla → o sembolün son MT5 işlemleri. */
function netColor(v: number | null): string {
  if (v === null || Math.abs(v) < 0.01) return "#929EB4";
  return v > 0 ? "#34D399" : "#F87171";
}

function fmtNet(v: number, digits = 0): string {
  return `${v >= 0 ? "+" : ""}${v.toLocaleString("tr-TR", { maximumFractionDigits: digits })} $`;
}

/** Günlere göre tablo — bot karşılığı: net R yerine net $, yön kırılımı aynı. */
function BotDayBreakdown({ days: rows }: { days: BotDay[] }) {
  const active = rows.filter((d) => d.n > 0);
  const maxAbs = Math.max(1, ...active.map((d) => Math.abs(d.net)));
  if (active.length === 0) {
    return <p className="py-6 text-center text-[14px] text-ink-2">Bu pencerede işlem yok.</p>;
  }
  return (
    <div className="space-y-1">
      <div className="grid grid-cols-[72px_40px_52px_1fr] gap-1.5 px-2 pb-1 text-[14px] text-ink-2 sm:grid-cols-[92px_58px_60px_1fr] sm:gap-2">
        <span>gün</span><span className="text-right">işlem</span><span className="text-right">isabet</span><span>net $ · yön</span>
      </div>
      {active.map((d, i) => (
        <motion.div
          key={d.day}
          initial={{ opacity: 0, x: -6 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: Math.min(i * 0.02, 0.3) }}
          className="grid grid-cols-[72px_40px_52px_1fr] items-center gap-1.5 rounded-xl px-2 py-1.5 text-[15px] odd:bg-raised sm:grid-cols-[92px_58px_60px_1fr] sm:gap-2"
        >
          <span className="tabular-nums text-ink-2">{dayLabel(d.day)}</span>
          <span className="text-right tabular-nums text-ink-2">{d.n}</span>
          <span className="text-right font-semibold tabular-nums" style={{ color: wrColor(d.win_rate) }}>
            {d.win_rate !== null ? `%${Math.round(d.win_rate)}` : "—"}
          </span>
          <div className="flex items-center gap-2">
            <span className="w-14 shrink-0 text-right font-semibold tabular-nums text-[14px] sm:text-[15px]" style={{ color: netColor(d.net) }}>
              {fmtNet(d.net)}
            </span>
            <div className="hidden min-w-0 flex-1 sm:block"><RBar value={d.net} max={maxAbs} /></div>
            <span className="flex shrink-0 gap-1">
              {d.BUY.n > 0 && (
                <span className="rounded px-1 py-px text-[14px] font-medium text-up ring-1 ring-up/25"
                  title={`BUY ${d.BUY.n} işlem · ${fmtNet(d.BUY.net)}`}>
                  A{d.BUY.n}
                </span>
              )}
              {d.SELL.n > 0 && (
                <span className="rounded px-1 py-px text-[14px] font-medium text-down ring-1 ring-down/25"
                  title={`SELL ${d.SELL.n} işlem · ${fmtNet(d.SELL.net)}`}>
                  S{d.SELL.n}
                </span>
              )}
            </span>
          </div>
        </motion.div>
      ))}
      <p className="px-2 pt-2 text-[14px] leading-relaxed text-ink-2">
        Gün = UTC takvim günü. A/S rozetleri o günkü BUY/SELL işlem sayısı (üzerine gel → net $).
      </p>
    </div>
  );
}

/** Yöne göre kart — bot karşılığı: TP/SL sayacı + net $, R yalnız geometri varsa. */
function BotDirectionCard({ dir, d, breakeven }: { dir: string; d: BotDirection; breakeven: number | null }) {
  const buy = dir === "BUY";
  const sessions = Object.entries(d.by_session).slice(0, 5);
  const maxHourN = Math.max(1, ...d.by_hour.map((h) => h.n));
  const beats = breakeven !== null && d.win_rate !== null && d.win_rate >= breakeven;
  return (
    <div className={cx("rounded-2xl border p-3.5", buy ? "border-up/20 bg-up/[0.03]" : "border-down/20 bg-down/[0.03]")}>
      <div className="flex items-center justify-between">
        <span className={cx("text-[15px] font-semibold", buy ? "text-up" : "text-down")}>
          {dir} <span className="text-ink-2">· {d.n} işlem</span>
        </span>
        <span className="text-right">
          <span className="text-base font-bold tabular-nums" style={{ color: wrColor(d.win_rate) }}>
            {d.win_rate !== null ? `%${Math.round(d.win_rate)}` : "—"}
          </span>
          <span className="ml-2 text-[16px] font-bold tabular-nums" style={{ color: netColor(d.net) }}>{fmtNet(d.net)}</span>
        </span>
      </div>

      <div className="relative mt-2">
        <ProgressBar pct={d.win_rate ?? 0} color={wrColor(d.win_rate)} />
        {breakeven !== null && (
          <div
            className="absolute -top-0.5 h-3.5 w-px bg-white/70"
            style={{ left: `${Math.min(100, breakeven)}%` }}
            title={`başabaş %${breakeven}`}
          />
        )}
      </div>
      <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[14px] text-ink-2">
        <span>işlem başı <span className="font-semibold" style={{ color: netColor(d.avg_net) }}>{d.avg_net !== null ? fmtNet(d.avg_net, 1) : "—"}</span></span>
        <span>{d.tp_hits} TP / {d.sl_hits} SL</span>
        {d.avg_r !== null && <span>ort. R <span className="font-semibold">{d.avg_r > 0 ? "+" : ""}{d.avg_r.toFixed(2)}</span></span>}
        {breakeven !== null && (
          <span className={beats ? "text-up" : "text-warn"}>
            {beats ? "başabaşın üstünde" : "başabaşın altında"}
          </span>
        )}
      </div>

      {sessions.length > 0 && (
        <div className="mt-3">
          <h5 className="mb-1 text-[14px] text-ink-2">seans</h5>
          <div className="space-y-1">
            {sessions.map(([name, s]) => (
              <div key={name} className="grid grid-cols-[76px_40px_56px_1fr] items-center gap-2 text-[14px]">
                <span className="text-ink-2">{name}</span>
                <span className="text-right tabular-nums text-ink-2">{s.n}</span>
                <span className="text-right font-semibold tabular-nums" style={{ color: wrColor(s.win_rate) }}>
                  {s.win_rate !== null ? `%${Math.round(s.win_rate)}` : "—"}
                </span>
                <span className="text-right font-semibold tabular-nums" style={{ color: netColor(s.net) }}>{fmtNet(s.net)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {d.by_hour.length > 0 && (
        <div className="mt-3">
          <h5 className="mb-1 text-[14px] text-ink-2">saat (UTC) — yükseklik işlem sayısı, renk net $</h5>
          <div className="flex h-12 items-end gap-px">
            {Array.from({ length: 24 }, (_, h) => {
              const b = d.by_hour.find((x) => x.hour === h);
              if (!b) return <div key={h} className="h-px flex-1 bg-raised" />;
              return (
                <div
                  key={h}
                  className="flex-1 rounded-t-sm"
                  style={{
                    height: `${Math.max(8, (b.n / maxHourN) * 100)}%`,
                    background: netColor(b.net),
                    opacity: 0.85,
                  }}
                  title={`${String(h).padStart(2, "0")}:00 UTC · ${b.n} işlem · ${b.win_rate !== null ? `%${Math.round(b.win_rate)}` : "—"} · ${fmtNet(b.net)}`}
                />
              );
            })}
          </div>
          <div className="mt-0.5 flex justify-between text-[14px] text-ink-2"><span>00</span><span>06</span><span>12</span><span>18</span><span>23</span></div>
        </div>
      )}
    </div>
  );
}

/** Sembole tıkla → bot'un gün/yön/işlem-defteri geçmişi (decider'ınkiyle aynı şekil). */
function BotSymbolHistoryView({ symbol, days }: { symbol: string; days: number }) {
  const { data, isLoading } = useBotSymbolHistory(symbol, days);
  const [tab, setTab] = useState<"day" | "dir" | "list">("list");
  if (isLoading || !data) return <Skeleton className="h-56 w-full" />;
  const s = data.summary;
  const dirs = ["BUY", "SELL"].filter((d) => data.by_direction[d]);
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-3 rounded-2xl bg-raised p-3">
        <Ring pct={s.win_rate ?? 0} color={wrColor(s.win_rate)} size={68} stroke={6}>
          <span className="text-base font-bold tabular-nums text-ink">
            {s.win_rate !== null ? `%${Math.round(s.win_rate)}` : "—"}
          </span>
        </Ring>
        <div className="min-w-0 flex-1 space-y-1 text-[15px] leading-relaxed text-ink-2">
          <div>
            <span className="text-lg font-bold tabular-nums" style={{ color: netColor(s.net) }}>{fmtNet(s.net)}</span>
            <span className="ml-1.5 text-ink-2">net · işlem başı {s.avg_net !== null ? fmtNet(s.avg_net, 1) : "—"}</span>
          </div>
          <div>
            <span className="font-semibold text-ink">{s.n}</span> işlem
            {" · "}<span className="text-up">{s.tp_hits} TP</span>
            {" / "}<span className="text-down">{s.sl_hits} SL</span>
          </div>
          {s.breakeven_wr !== null && (
            <div className={s.above_breakeven ? "text-up" : "text-warn"}>
              başabaş isabet %{s.breakeven_wr} (planlı RR {s.rr_typical}) — {s.above_breakeven ? "üstünde, kâr tarafı" : "altında, isabet yüksek görünse de net kayıp"}
            </div>
          )}
          <div className="text-ink-2">
            {s.active_days} işlem günü
            {s.best_day && <> · en iyi <span className="text-up">{dayLabel(s.best_day.day)} {fmtNet(s.best_day.net)}</span></>}
            {s.worst_day && <> · en kötü <span className="text-down">{dayLabel(s.worst_day.day)} {fmtNet(s.worst_day.net)}</span></>}
          </div>
          {s.with_geometry < s.n && (
            <div className="text-ink-2">
              {s.with_geometry}/{s.n} işlemde giriş/SL bilgisi var (R hesaplanabilir) — geri kalanı 2026-08-27 zenginleştirmesinden önce kaydedilmiş.
            </div>
          )}
        </div>
      </div>

      <div className="mb-3">
        <CsvExportBar symbol={symbol} compact />
      </div>

      <div className="mb-3 flex gap-1.5">
        {([["day", "Günlere göre"], ["dir", "Yöne göre"], ["list", "İşlemler"]] as const).map(([k, label]) => (
          <button
            key={k}
            onClick={() => setTab(k)}
            className={cx(
              "min-h-[44px] rounded-full px-4 text-[15px] font-medium transition",
              tab === k ? "bg-brand/20 text-brand ring-1 ring-brand/30" : "text-ink-2 hover:text-ink-2",
            )}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "day" && <BotDayBreakdown days={data.by_day} />}
      {tab === "dir" && (
        dirs.length === 0 ? (
          <p className="py-6 text-center text-[14px] text-ink-2">Bu pencerede işlem yok.</p>
        ) : (
          <div className="space-y-3">
            {dirs.map((d) => (
              <BotDirectionCard key={d} dir={d} d={data.by_direction[d]} breakeven={s.breakeven_wr} />
            ))}
          </div>
        )
      )}
      {tab === "list" && <BotTradeLog decisions={data.decisions} />}
    </div>
  );
}

/** Sembole tıkla → bot'un o semboldeki gün/yön/işlem-defteri geçmişi (decider'ınkiyle aynı panel şekli). */
function TradesSheet({ symbol, days, onClose }: { symbol: string; days: number; onClose: () => void }) {
  return (
    <Sheet onClose={onClose} title={`${symbol}: bot ne yaptı?`} badge={<Badge>{`${days} gün`}</Badge>}>
        <div className="overflow-y-auto px-5 py-4">
          <BotSymbolHistoryView symbol={symbol} days={days} />
        </div>
    </Sheet>
  );
}

export default function RemoteBotBoard({ days }: { days: number }) {
  const { data: status, isLoading: statusLoading, isError } = useRemoteStatus();
  const { data: bot } = useBotPerformance(days);
  const { data: decider } = useDeciderStats(days);
  const command = useRemoteCommand();
  const [confirmRestart, setConfirmRestart] = useState(false);
  const [openSymbol, setOpenSymbol] = useState<string | null>(null);
  const [deciderDetail, setDeciderDetail] = useState(false);

  const online = status?.online ?? false;
  const openPositions = status?.meta?.open_positions;
  const healthIssues = online ? status?.health?.issues ?? [] : [];

  const send = (kind: "sync_lessons" | "git_pull" | "restart_bot", label: string, payload?: Record<string, unknown>) =>
    command.mutate(
      { kind, payload },
      {
        onSuccess: (run) => {
          toast.success(`${label} sıraya alındı, 30 saniye içinde başlar`);
          emitOpenRun(run.run_id);
        },
        onError: (e) => toast.error(`${label} gönderilemedi: ${(e as Error).message}`),
      }
    );

  const handleRestart = () => {
    if (!confirmRestart) {
      setConfirmRestart(true);
      setTimeout(() => setConfirmRestart(false), 4000);
      return;
    }
    setConfirmRestart(false);
    send("restart_bot", "Bot yeniden başlatma", { wait_max_minutes: 120 });
  };

  return (
    <Section
      id="canli-bot"
      title="Canlı bot ne yapıyor?"
      subtitle="Gerçek işlemler, sonuçları ve botun çalıştığı bilgisayar."
    >
      <div className="grid gap-5 lg:grid-cols-3">
        {/* ── Kutu durumu + kumanda ── */}
        <GlassCard>
          <div className="mb-4 flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-[16px] font-semibold text-ink-2">
              <MonitorSmartphone size={15} /> MT5 bilgisayarı
            </h3>
            {statusLoading ? (
              <Skeleton className="h-6 w-24" />
            ) : online ? (
              <span className="flex items-center gap-1.5 rounded-full bg-up/10 px-2.5 py-1 text-[15px] font-medium text-up">
                <PulseDot /> çevrimiçi
              </span>
            ) : (
              <span className="flex items-center gap-1.5 rounded-full bg-down/10 px-2.5 py-1 text-[15px] font-medium text-down">
                <WifiOff size={11} /> çevrimdışı
              </span>
            )}
          </div>

          {!online && !statusLoading && (
            <p className="mb-4 rounded-xl bg-warn/[0.06] p-3 text-[15px] leading-relaxed text-warn">
              {isError || !status?.last_seen
                ? "Evrim Ajanı henüz hiç bağlanmadı. Kurulum: MT5 kutusunda remote_agent/README.md — 5 dakika, tek seferlik."
                : `Ajan son ${timeAgo(status.last_seen)} görüldü. Kutuda start_agent.bat çalışıyor mu?`}
            </p>
          )}

          {healthIssues.length > 0 && (
            <div className="mb-4 rounded-xl bg-down/[0.08] p-3 text-[15px] leading-relaxed text-down">
              <p className="mb-1 font-semibold">Bilgisayar açık ama bir sorun var:</p>
              <ul className="list-disc space-y-0.5 pl-4">
                {healthIssues.map((issue) => (
                  <li key={issue.code}>{issue.message}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="space-y-2 text-[14px] text-ink-2">
            <div className="flex justify-between">
              <span>Son haber</span>
              <span className="text-ink">{status?.last_seen ? timeAgo(status.last_seen) : "—"}</span>
            </div>
            <div className="flex justify-between">
              <span>Açık işlem</span>
              <span className="text-ink">{typeof openPositions === "number" && openPositions >= 0 ? openPositions : "—"}</span>
            </div>
            <div className="flex justify-between">
              <span>Bekleyen komut</span>
              <span className="text-ink">
                {status ? `${status.pending_commands} bekliyor · ${status.running_commands} çalışıyor` : "—"}
              </span>
            </div>
          </div>

          <div className="mt-5 grid gap-2">
            <motion.button
              whileTap={{ scale: 0.97 }}
              onClick={() => send("sync_lessons", "Ders senkronu")}
              disabled={command.isPending}
              className="flex items-center justify-center gap-2 min-h-[44px] rounded-full bg-brand px-3 text-[15px] font-semibold text-canvas transition disabled:opacity-40"
            >
              {command.isPending ? <Loader2 size={13} className="animate-spin" /> : <Sparkles size={13} />}
              Dersleri Claude'a gönder
            </motion.button>
            <div className="grid grid-cols-2 gap-2">
              <motion.button
                whileTap={{ scale: 0.97 }}
                onClick={() => send("git_pull", "Git pull")}
                disabled={command.isPending}
                className="flex items-center justify-center gap-1.5 min-h-[44px] rounded-full bg-raised px-4 text-[15px] font-medium text-ink-2 transition hover:bg-white/[0.1] disabled:opacity-40"
              >
                <GitPullRequest size={13} /> Kodu güncelle
              </motion.button>
              <motion.button
                whileTap={{ scale: 0.97 }}
                onClick={handleRestart}
                disabled={command.isPending}
                className={cx(
                  "flex items-center justify-center gap-1.5 min-h-[44px] rounded-full px-4 text-[15px] font-medium transition disabled:opacity-40",
                  confirmRestart
                    ? "bg-down/25 text-down ring-1 ring-down/60"
                    : "bg-raised text-ink-2 hover:bg-white/[0.1]"
                )}
                title="Açık pozisyon varsa kapanmasını bekler"
              >
                <Power size={13} /> {confirmRestart ? "Emin misin?" : "Botu yeniden başlat"}
              </motion.button>
            </div>
            <p className="text-center text-[14px] text-ink-2">
              Açık işlem varsa yeniden başlamadan önce kapanmasını bekler.
            </p>
          </div>
        </GlassCard>

        {/* ── Bot performansı ── */}
        <GlassCard>
          <h3 className="mb-2.5 flex items-center gap-2 text-[16px] font-semibold text-ink-2">
            <Bot size={15} /> Botun işlemleri
            <span className="text-[14px] font-normal text-ink-2">son {days} gün · anlık</span>
          </h3>
          <div className="mb-3">
            <CsvExportBar compact />
          </div>
          {/* Sessiz bayat veri koruması (2026-08-26): ajan çevrimiçi görünürken
              bot_trades senkronu durabiliyor. Yaş eşiği aşılırsa panel susmaz. */}
          {bot?.data_age_hours != null && bot.data_age_hours > TRADE_STALE_HOURS && (
            <div className="mb-3 rounded-xl bg-warn/[0.06] px-3 py-2 text-[15px] leading-snug text-warn">
              <p>
                Son işlem <span className="font-semibold">{Math.round(bot.data_age_hours / 24)} gün</span> önce
                ({bot.last_trade_at ? timeAgo(bot.last_trade_at) : "—"}) — bu karne o tarihte donmuş.
              </p>
              {/* Sebebi ajanın kendi raporundan söyle; tahmin ettirme. */}
              {status?.trade_sync?.reported ? (
                status.trade_sync.ok === false ? (
                  <p className="mt-1 text-down">
                    Sebep: kutudaki ajan MT5&apos;ten işlem geçmişini OKUYAMIYOR
                    ({status.trade_sync.fail_streak} tur üst üste
                    {status.trade_sync.error ? ` · ${status.trade_sync.error}` : ""}).
                    MT5 terminali açık mı, ajan aynı hesaba bağlı mı?
                  </p>
                ) : (
                  <p className="mt-1 text-ink-2">
                    {status.health?.ok === false
                      ? "Kutu sağlık denetimi sorun bildiriyor — sebep büyük olasılıkla MT5 Kutusu kartındaki uyarıda."
                      : "Ajanın MT5 okuması sağlıklı — demek ki bot bu sürede gerçekten pozisyon kapatmadı (açık pozisyon bekliyor olabilir)."}
                  </p>
                )
              ) : (
                <p className="mt-1 text-ink-2">
                  Kutuda eski ajan sürümü çalışıyor (senkron sağlığı bildirilmiyor) —
                  <code className="ml-1">git pull</code> sonrası sebep burada görünecek.
                </p>
              )}
            </div>
          )}
          {!bot || bot.total_trades === 0 ? (
            <p className="rounded-xl border border-dashed border-line/10 p-4 text-center text-[14px] text-ink-2">
              {online
                ? "Henüz işlem verisi gelmedi — ilk push 5 dk içinde."
                : "Ajan bağlanınca son 30 günün MT5 işlemleri otomatik yüklenecek."}
            </p>
          ) : (
            <div className="flex flex-col items-center">
              <Ring pct={bot.win_rate ?? 0} color={wrColor(bot.win_rate)} size={120}>
                <span className="text-3xl font-bold tabular-nums text-ink">
                  {bot.win_rate !== null ? `%${bot.win_rate}` : "—"}
                </span>
                <span className="text-[14px] text-ink-2">{bot.total_trades} işlem</span>
              </Ring>
              <p className={cx("mt-2 text-[16px] font-bold tabular-nums", bot.net_profit >= 0 ? "text-up" : "text-down")}>
                {bot.net_profit >= 0 ? "+" : ""}
                {bot.net_profit.toLocaleString("tr-TR")} $
              </p>
              <div className="mt-4 w-full space-y-1">
                {Object.entries(bot.by_symbol).map(([sym, s], i) => (
                  <motion.button
                    key={sym}
                    {...stagger(i)}
                    onClick={() => setOpenSymbol(sym)}
                    className="flex w-full items-center gap-2 rounded-lg px-1.5 py-2 min-h-[44px] text-[14px] transition hover:bg-raised"
                    title="Son işlemleri aç"
                  >
                    <span className="w-20 shrink-0 truncate text-left font-medium text-ink-2">{sym}</span>
                    <div className="flex-1">
                      <ProgressBar pct={s.win_rate ?? 0} color={wrColor(s.win_rate)} delay={i * 0.05} />
                    </div>
                    <span className="w-24 shrink-0 text-right tabular-nums text-ink-2">
                      %{s.win_rate ?? "—"} · {s.n} işlem
                    </span>
                  </motion.button>
                ))}
              </div>
            </div>
          )}
        </GlassCard>

        {/* ── Decider karnesi + komut geçmişi ── */}
        <GlassCard>
          <h3 className="mb-4 flex items-center gap-2 text-[16px] font-semibold text-ink-2">
            <Wifi size={15} /> Claude'un kararları
            {decider && decider.total_decisions > 0 && (
              decider.active ? (
                <span className="flex items-center gap-1 rounded-full bg-up/10 px-2 py-0.5 text-[14px] font-medium text-up">
                  <PulseDot /> aktif
                </span>
              ) : (
                <span className="rounded-full border border-line/10 bg-ink-4/10 px-2 py-0.5 text-[14px] font-medium text-ink-2">
                  {decider.last_decision_at ? `son karar ${timeAgo(decider.last_decision_at)}` : "beklemede"}
                </span>
              )
            )}
          </h3>
          {decider && decider.total_decisions > 0 ? (
            <div className="mb-4">
              {/* İşlem kararlarının kazanma oranı (WAIT'ler sonuçsuz — WR'a girmez) */}
              <div className="mb-2.5 flex items-center gap-3">
                {decider.win_rate !== null && (
                  <button
                    onClick={() => setDeciderDetail(true)}
                    className="rounded-full transition hover:scale-105"
                    title="Sembol × yön istatistiğini aç"
                  >
                    <Ring pct={decider.win_rate} color={wrColor(decider.win_rate)} size={64} stroke={6}>
                      <span className="text-lg font-bold tabular-nums text-ink">%{Math.round(decider.win_rate)}</span>
                    </Ring>
                  </button>
                )}
                <div className="text-[14px] leading-relaxed text-ink-2">
                  <div><span className="font-semibold text-ink">{decider.open_count}</span> işlem kararı · <span className="font-semibold text-ink">{decider.resolved}</span> sonuçlandı</div>
                  <div><span className="font-semibold text-ink-2">{decider.wait_count}</span> bekle (WAIT) kararı</div>
                  <div className="text-ink-2">toplam {decider.total_decisions} karar / son {decider.days} gün</div>
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {Object.entries(decider.decisions)
                  .sort((a, b) => b[1] - a[1])
                  .map(([d, n]) => (
                    <Badge key={d} tone={d.includes("BUY") ? "green" : d.includes("SELL") ? "red" : "slate"}>
                      {d === "WAIT" ? "bekle" : d} × {n}
                    </Badge>
                  ))}
              </div>
            </div>
          ) : (
            <p className="mb-4 rounded-xl border border-dashed border-line/10 p-3 text-center text-[15px] text-ink-2">
              Decider kararı henüz gelmedi — MT5 kutusundaki ajan push edince görünür.
            </p>
          )}

          <h4 className="mb-1.5 text-[15px] font-semibold text-ink-2">Son komutlar</h4>
          {(status?.recent_commands?.length ?? 0) === 0 ? (
            <p className="py-3 text-center text-[15px] text-ink-2">Henüz komut gönderilmedi.</p>
          ) : (
            <div className="space-y-0.5">
              {status!.recent_commands.slice(0, 7).map((c) => (
                <CommandRow key={c.id} cmd={c} />
              ))}
            </div>
          )}
        </GlassCard>
      </div>

      {/* Bot ↔ Decider yakın-zaman kıyası + karşılıklı dersler */}
      <BotVsDeciderCard days={days} />

      <AnimatePresence>
        {openSymbol && <TradesSheet symbol={openSymbol} days={days} onClose={() => setOpenSymbol(null)} />}
        {deciderDetail && <DeciderDetailSheet days={days} onClose={() => setDeciderDetail(false)} />}
      </AnimatePresence>
    </Section>
  );
}
