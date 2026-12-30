"use client";

/**
 * Bot İşlem Defteri — DeciderTradeLog'un gerçek MT5 işlemleri karşılığı.
 *
 * Aynı gün-gruplu / satır-açılır yapı, ama veri kaynağı farklı: decider'da
 * LLM gerekçesi + MFE/MAE yol izi var, bot'ta bunlar YOK — MT5 yalnız
 * giriş/çıkış fiyatı, planlanan SL/TP ve $ sonucu taşır. 2026-08-27'den
 * önceki işlemlerde giriş/SL/TP hiç kaydedilmemişti (agent 1.2 ile
 * zenginleştirme başladı); böyle satırlarda `entry`/`sl`/`tp`/`r` null
 * gelir ve bileşen bunu "geometri yok" olarak sessizce atlar — uydurmaz.
 *
 * Birincil metrik NET $'dır (bot'un gerçek kâr/zararı budur); R yalnızca
 * geometri mevcutsa (giriş+SL bilinen işlemler) ikincil olarak gösterilir.
 */

import { useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ChevronDown, Gavel } from "lucide-react";

import type { BotTradeRow } from "@/lib/api/evolution";
import { Badge, cx } from "./ui";

function netColor(v: number | null | undefined): string {
  if (v === null || v === undefined) return "#929EB4";
  if (v > 0) return "#34D399";
  if (v < 0) return "#F87171";
  return "#B8C2D4";
}

function fmtNet(v: number): string {
  return `${v >= 0 ? "+" : ""}${v.toLocaleString("tr-TR", { maximumFractionDigits: 2 })} $`;
}

function fmtR(v: number | null): string {
  if (v === null) return "—";
  return `${v > 0 ? "+" : ""}${v.toFixed(2)}R`;
}

function fmtPrice(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return v.toLocaleString("tr-TR", { maximumFractionDigits: 3 });
}

function hhmm(iso: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return `${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")}`;
}

function dayLabel(day: string): string {
  const d = new Date(`${day}T12:00:00Z`);
  return d.toLocaleDateString("tr-TR", {
    day: "numeric", month: "long", weekday: "short", timeZone: "UTC",
  });
}

/** Girişten TP ve SL'e uzaklığı gösteren şerit — yalnız ikisi de biliniyorsa. */
function GeometryBar({ t }: { t: BotTradeRow }) {
  if (t.entry === null || t.sl === null || t.tp === null) return null;
  const tpDist = Math.abs(t.tp - t.entry);
  const slDist = Math.abs(t.entry - t.sl);
  if (!tpDist || !slDist) return null;
  const total = tpDist + slDist;
  const tpPct = (tpDist / total) * 100;
  const won = t.exit_reason === "TP";
  const lost = t.exit_reason === "SL";
  const rr = slDist > 0 ? tpDist / slDist : null;
  return (
    <div className="mt-2">
      <div className="flex h-1.5 overflow-hidden rounded-full bg-raised">
        <div
          className={cx("transition-opacity", lost ? "opacity-100" : "opacity-40")}
          style={{ width: `${100 - tpPct}%`, background: "#F87171" }}
          title={`SL mesafesi ${slDist.toFixed(2)} puan`}
        />
        <div
          className={cx("transition-opacity", won ? "opacity-100" : "opacity-40")}
          style={{ width: `${tpPct}%`, background: "#34D399" }}
          title={`TP mesafesi ${tpDist.toFixed(2)} puan`}
        />
      </div>
      <div className="mt-0.5 flex justify-between text-[14px] tabular-nums text-ink-2">
        <span>SL {slDist.toFixed(2)} puan</span>
        <span className={cx(rr && rr < 1 ? "text-warn" : "text-ink-2")}>
          {rr !== null ? `planlı RR ${rr.toFixed(2)}` : ""}
        </span>
        <span>TP {tpDist.toFixed(2)} puan</span>
      </div>
    </div>
  );
}

function Field({
  label, value, tone, strong,
}: {
  label: string; value: string; tone?: "green" | "red"; strong?: boolean;
}) {
  return (
    <div>
      <div className="text-[14px] text-ink-2">{label}</div>
      <div
        className={cx(
          strong ? "font-semibold text-ink" : "text-ink-2",
          tone === "green" && "text-up",
          tone === "red" && "text-down",
        )}
      >
        {value}
      </div>
    </div>
  );
}

/**
 * Kural detayı — açılan satırın üzerine BİR KEZ DAHA tıklayınca çıkar.
 * Strateji ailesi (magic'ten) her zaman kesin; momentum/SR'da ayrıca bot'un
 * kaydettiği "parmak izi" (voters/eşik/seans/backend güveni) de gösterilir —
 * diğer stratejilerde bu ayrıntı bot tarafında hiç tutulmuyor, uydurulmaz.
 */
function RuleCard({ t }: { t: BotTradeRow }) {
  const fp = t.fingerprint;
  return (
    <div className="mt-2 rounded-xl bg-warn/[0.04] px-3 py-2.5">
      <div className="flex items-start gap-2">
        <Gavel size={13} className="mt-0.5 shrink-0 text-warn" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[15px] font-semibold text-warn">{t.strategy.label}</span>
            <Badge tone="slate">{t.strategy.code}</Badge>
          </div>
          <p className="mt-1 text-[14px] leading-snug text-ink-2">{t.strategy.note}</p>
        </div>
      </div>

      {fp ? (
        <div className="mt-2.5 grid grid-cols-2 gap-x-4 gap-y-1 border-t border-line/10 pt-2 text-[14px] tabular-nums sm:grid-cols-3">
          {fp.voters.length > 0 && (
            <div className="col-span-2 sm:col-span-3">
              <div className="text-[14px] text-ink-2">oy veren modeller</div>
              <div className="mt-0.5 flex flex-wrap gap-1">
                {fp.voters.map((v) => (
                  <Badge key={v} tone="blue">{v}</Badge>
                ))}
              </div>
            </div>
          )}
          {fp.mom_stretch !== null && (
            <Field
              label="momentum gerginliği / eşik"
              value={`${fp.mom_stretch.toFixed(2)} / ${fp.mom_threshold?.toFixed(2) ?? "—"}`}
            />
          )}
          {fp.entry_type && <Field label="giriş tipi" value={fp.entry_type} />}
          {fp.tp_source && <Field label="TP kaynağı" value={fp.tp_source} />}
          {fp.rr_planned !== null && <Field label="planlı RR" value={fp.rr_planned.toFixed(2)} />}
          {fp.backend_action && <Field label="backend kararı" value={fp.backend_action} />}
          {fp.backend_confidence !== null && (
            <Field label="backend güveni" value={`%${Math.round(fp.backend_confidence)}`} />
          )}
          {fp.priority !== null && <Field label="öncelik skoru" value={fp.priority.toFixed(2)} />}
          {fp.lot_mult !== null && <Field label="lot çarpanı" value={`×${fp.lot_mult.toFixed(2)}`} />}
        </div>
      ) : (
        <p className="mt-2 border-t border-line/10 pt-2 text-[14px] leading-snug text-ink-2">
          Bu strateji için detaylı giriş kaydı (oy/eşik) tutulmuyor — bot yalnız
          Momentum/Destek-Direnç girişlerinde "parmak izi" yazıyor. Strateji
          ailesi (yukarıda) yine de kesin: magic numarasından geliyor.
        </p>
      )}
    </div>
  );
}

function TradeRow({ t }: { t: BotTradeRow }) {
  const [open, setOpen] = useState(false);
  const [showRule, setShowRule] = useState(false);
  const hasGeometry = t.entry !== null;

  return (
    <div className="rounded-xl odd:bg-raised">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex min-h-[44px] w-full flex-wrap items-center gap-x-2 gap-y-1 px-2.5 py-2 text-left text-[15px] transition hover:bg-raised"
      >
        <span className="w-[44px] shrink-0 tabular-nums text-ink-2">{hhmm(t.ts)}</span>
        <span
          className={cx(
            "w-[44px] shrink-0 font-semibold",
            t.direction === "BUY" ? "text-up"
              : t.direction === "SELL" ? "text-down" : "text-ink-2",
          )}
        >
          {t.direction ?? "?"}
        </span>
        {hasGeometry ? (
          <span className="shrink-0 tabular-nums text-ink-2">
            {fmtPrice(t.entry)}
            <span className="mx-1 text-ink-2">→</span>
            <span className={t.win ? "text-up" : "text-down"}>
              {fmtPrice(t.exit)}
            </span>
          </span>
        ) : (
          <span className="shrink-0 tabular-nums text-ink-2">{fmtPrice(t.exit)}</span>
        )}
        <span className="ml-auto flex shrink-0 items-center gap-2">
          {t.r !== null && (
            <span className="tabular-nums text-ink-2">{fmtR(t.r)}</span>
          )}
          <span className="font-semibold tabular-nums" style={{ color: netColor(t.net) }}>
            {fmtNet(t.net)}
          </span>
          <Badge tone={t.exit_reason === "TP" ? "green" : t.exit_reason === "SL" ? "red" : "slate"}>
            {t.exit_reason === "manuel" ? "manuel" : t.exit_reason}
          </Badge>
          <ChevronDown
            size={12}
            className={cx("text-ink-2 transition-transform", open && "rotate-180")}
          />
        </span>
      </button>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.18 }}
            className="overflow-hidden"
          >
            <div className="px-2.5 pb-2.5 pt-0.5">
              <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-[14px] tabular-nums sm:grid-cols-4">
                <Field label="giriş" value={fmtPrice(t.entry)} />
                <Field label="hedef (TP)" value={fmtPrice(t.tp)} tone="green" />
                <Field label="stop (SL)" value={fmtPrice(t.sl)} tone="red" />
                <Field
                  label="çıkış"
                  value={fmtPrice(t.exit)}
                  tone={t.win ? "green" : "red"}
                />
                <Field label="net" value={fmtNet(t.net)} strong />
                <Field label="R (planlı SL'e göre)" value={fmtR(t.r)} />
                <Field label="lot" value={t.volume !== null ? `${t.volume}` : "—"} />
                <Field label="seans" value={t.session} />
                <Field
                  label="komisyon"
                  value={t.commission !== null ? `${t.commission.toFixed(2)} $` : "—"}
                />
                <Field label="swap" value={t.swap !== null ? `${t.swap.toFixed(2)} $` : "—"} />
              </div>
              <GeometryBar t={t} />
              {!hasGeometry && (
                <p className="mt-2 text-[14px] leading-snug text-ink-2">
                  Bu işlem 2026-08-27 zenginleştirmesinden ÖNCE kaydedilmiş — giriş/SL/TP/R yok.
                </p>
              )}
              {t.comment && (
                <p className="mt-2 text-[14px] leading-snug text-ink-2">
                  <span className="text-ink-2">MT5 · </span>{t.comment}
                </p>
              )}

              {/* Satır zaten açık — BİR KEZ DAHA tıklayınca hangi kurala göre
                  açıldığı çıkar (magic→strateji + varsa momentum/SR parmak izi). */}
              <button
                onClick={(e) => { e.stopPropagation(); setShowRule((v) => !v); }}
                className="mt-2.5 flex items-center gap-1.5 text-[14px] font-medium text-warn transition hover:text-warn"
              >
                <Gavel size={11} />
                Hangi kurala göre açıldı?
                <ChevronDown size={11} className={cx("transition-transform", showRule && "rotate-180")} />
              </button>
              <AnimatePresence initial={false}>
                {showRule && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: "auto", opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.16 }}
                    className="overflow-hidden"
                  >
                    <RuleCard t={t} />
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function DayHeader({
  day, rows, expanded, onToggle,
}: {
  day: string; rows: BotTradeRow[]; expanded: boolean; onToggle: () => void;
}) {
  const tp = rows.filter((r) => r.exit_reason === "TP").length;
  const sl = rows.filter((r) => r.exit_reason === "SL").length;
  const net = rows.reduce((a, r) => a + r.net, 0);

  return (
    <button
      onClick={onToggle}
      className="sticky top-0 z-10 flex min-h-[44px] w-full items-center gap-2 rounded-lg bg-raised px-2.5 py-1.5 text-left backdrop-blur transition hover:bg-raised"
    >
      <ChevronDown
        size={13}
        className={cx("shrink-0 text-ink-2 transition-transform", !expanded && "-rotate-90")}
      />
      <span className="text-[15px] font-semibold text-ink-2">{dayLabel(day)}</span>
      <span className="text-[14px] text-ink-2">{rows.length} işlem</span>
      <span className="ml-auto flex items-center gap-2 text-[14px] tabular-nums">
        {(tp > 0 || sl > 0) && (
          <span>
            <span className="text-up">{tp} TP</span>
            <span className="mx-1 text-ink-2">/</span>
            <span className="text-down">{sl} SL</span>
          </span>
        )}
        <span className="font-semibold" style={{ color: netColor(net) }}>
          {fmtNet(net)}
        </span>
      </span>
    </button>
  );
}

export default function BotTradeLog({ decisions }: { decisions: BotTradeRow[] }) {
  const [only, setOnly] = useState<"all" | "BUY" | "SELL">("all");
  const [collapsed, setCollapsed] = useState<Set<string>>(() => new Set());

  const byDay = useMemo(() => {
    const rows = decisions.filter((d) => (only === "all" ? true : d.direction === only));
    const map = new Map<string, BotTradeRow[]>();
    for (const r of rows) {
      const list = map.get(r.day);
      if (list) list.push(r);
      else map.set(r.day, [r]);
    }
    return Array.from(map.entries()).sort((a, b) => b[0].localeCompare(a[0]));
  }, [decisions, only]);

  const toggle = (day: string) =>
    setCollapsed((prev) => {
      const next = new Set(prev);
      if (next.has(day)) next.delete(day);
      else next.add(day);
      return next;
    });

  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center gap-1.5">
        {([["all", "Hepsi"], ["BUY", "Alış"], ["SELL", "Satış"]] as const).map(([k, label]) => (
          <button
            key={k}
            onClick={() => setOnly(k)}
            className={cx(
              "min-h-[44px] rounded-full px-4 text-[15px] transition",
              only === k
                ? "bg-overlay font-semibold text-ink"
                : "text-ink-2 hover:text-ink-2",
            )}
          >
            {label}
          </button>
        ))}
        <span className="ml-auto text-[14px] text-ink-2">
          Ayrıntı için satıra dokun
        </span>
      </div>

      {byDay.length === 0 && (
        <p className="py-6 text-center text-[14px] text-ink-2">Bu filtrede işlem yok.</p>
      )}

      <div className="space-y-2">
        {byDay.map(([day, rows]) => {
          const expanded = !collapsed.has(day);
          return (
            <div key={day}>
              <DayHeader day={day} rows={rows} expanded={expanded} onToggle={() => toggle(day)} />
              {expanded && (
                <div className="mt-0.5 space-y-0.5">
                  {rows.map((r, i) => (
                    <TradeRow key={`${r.ts}-${i}`} t={r} />
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
