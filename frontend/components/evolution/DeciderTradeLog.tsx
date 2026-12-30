"use client";

/**
 * Decider İşlem Defteri — "hangi gün, hangi işlemde, ne kadar TP/SL yaptı".
 *
 * Karar listesi eskiden yalnız yön + gerekçe gösteriyordu; işlemin GEOMETRİSİ
 * (giriş, hedef, stop, gerçekleşen çıkış) ve YOL İZİ (nereye kadar gitti, ne
 * kadar geri çekildi) görünmüyordu. Bu bileşen kararları güne göre gruplar,
 * her günün net R'ını başlıkta verir ve satır açıldığında işlemin tam
 * dökümünü gösterir.
 *
 * Okuma kuralı: **brüt R değil net R** karar metriğidir (spread düşülmüş).
 * MFE/MAE ikilisi "kazandı/kaybetti" ikiliğinin arkasını anlatır: MAE'si
 * yüksek bir kazanç şanslı, MFE'si yüksek bir kayıp ise kaçırılmış kârdır.
 */

import { useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ChevronDown, TrendingDown, TrendingUp } from "lucide-react";

import type { DeciderDecision } from "@/lib/api/evolution";
import { Badge, cx } from "./ui";

function rColor(v: number | null | undefined): string {
  if (v === null || v === undefined) return "#B3A1AD";
  if (v > 0.05) return "#7FDCA6";
  if (v < -0.05) return "#FF9184";
  return "#D6C6CF";
}

function fmtR(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined) return "—";
  return `${v > 0 ? "+" : ""}${v.toFixed(digits)}R`;
}

function fmtPrice(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return v.toLocaleString("tr-TR", { maximumFractionDigits: 2 });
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

/** Girişten TP ve SL'e uzaklığı ölçekli gösteren minik şerit. */
function GeometryBar({ d }: { d: DeciderDecision }) {
  const tp = d.tp_distance;
  const sl = d.sl_distance;
  if (!tp || !sl) return null;
  const total = tp + sl;
  const tpPct = (tp / total) * 100;
  const won = d.outcome === "WIN";
  const lost = d.outcome === "LOSS";
  return (
    <div className="mt-2">
      <div className="flex h-1.5 overflow-hidden rounded-full bg-raised">
        <div
          className={cx("transition-opacity", lost ? "opacity-100" : "opacity-40")}
          style={{ width: `${100 - tpPct}%`, background: "#FF9184" }}
          title={`SL mesafesi ${sl} puan`}
        />
        <div
          className={cx("transition-opacity", won ? "opacity-100" : "opacity-40")}
          style={{ width: `${tpPct}%`, background: "#7FDCA6" }}
          title={`TP mesafesi ${tp} puan`}
        />
      </div>
      <div className="mt-0.5 flex justify-between text-[14px] tabular-nums text-ink-2">
        <span>SL {sl} puan</span>
        <span className={cx(d.rr && d.rr < 1 ? "text-warn" : "text-ink-2")}>
          RR {d.rr?.toFixed(2) ?? "—"}
        </span>
        <span>TP {tp} puan</span>
      </div>
    </div>
  );
}

/** Yol izi: lehte en uzak (MFE) ve aleyhte en dip (MAE) nokta. */
function PathTrace({ d }: { d: DeciderDecision }) {
  if (d.mfe_r === null && d.mae_r === null) return null;
  const note =
    d.outcome === "WIN" && (d.mae_r ?? 0) >= 0.7
      ? "Kazandı ama stopun dibine kadar gitti — şanslı kazanç."
      : d.outcome === "LOSS" && (d.mfe_r ?? 0) >= 0.5
        ? "Hedefin yarısını geçmişti, sonra dönüp stop oldu — kaçırılmış kâr."
        : null;
  return (
    <div className="mt-2 rounded-lg bg-raised px-2 py-1.5">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[14px] tabular-nums">
        <span className="flex items-center gap-1 text-up">
          <TrendingUp size={11} /> en iyi {fmtR(d.mfe_r, 2)}
        </span>
        <span className="flex items-center gap-1 text-down">
          <TrendingDown size={11} /> en kötü −{Math.abs(d.mae_r ?? 0).toFixed(2)}R
        </span>
        {d.tp_progress !== null && (
          <span className="text-ink-2">hedefe %{Math.round(d.tp_progress * 100)}</span>
        )}
        {d.bars_to_outcome !== null && (
          <span className="text-ink-2">{d.bars_to_outcome} barda bitti</span>
        )}
      </div>
      {note && <p className="mt-1 leading-snug text-[14px] text-warn">{note}</p>}
    </div>
  );
}

function TradeRow({ d }: { d: DeciderDecision }) {
  const [open, setOpen] = useState(false);
  const isOpen = d.action === "OPEN";
  const shownR = d.r_net ?? d.r;

  return (
    <div className="rounded-xl odd:bg-raised">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex min-h-[44px] w-full flex-wrap items-center gap-x-2 gap-y-1 px-2.5 py-2 text-left text-[15px] transition hover:bg-raised"
      >
        <span className="w-[44px] shrink-0 tabular-nums text-ink-2">{hhmm(d.ts)}</span>
        <span
          className={cx(
            "w-[44px] shrink-0 font-semibold",
            d.direction === "BUY" ? "text-up"
              : d.direction === "SELL" ? "text-down" : "text-ink-2",
          )}
        >
          {d.direction ?? "bekle"}
        </span>
        {isOpen && d.entry !== null ? (
          <span className="shrink-0 tabular-nums text-ink-2">
            {fmtPrice(d.entry)}
            {d.exit_price !== null && (
              <>
                <span className="mx-1 text-ink-2">→</span>
                <span className={d.outcome === "WIN" ? "text-up" : "text-down"}>
                  {fmtPrice(d.exit_price)}
                </span>
              </>
            )}
          </span>
        ) : (
          <span className="truncate text-ink-2">{d.session}</span>
        )}
        <span className="ml-auto flex shrink-0 items-center gap-2">
          {shownR !== null && (
            <span className="font-semibold tabular-nums" style={{ color: rColor(shownR) }}>
              {fmtR(shownR)}
            </span>
          )}
          {d.outcome ? (
            <Badge tone={d.outcome === "WIN" ? "green" : "red"}>
              {d.outcome === "WIN" ? "TP" : "SL"}
            </Badge>
          ) : isOpen ? (
            <Badge tone="blue">açık</Badge>
          ) : d.cf_r !== null ? (
            <span
              className="tabular-nums text-ink-2"
              title="beklemenin karşı-olgusu: açsaydı ne olurdu"
            >
              cf {fmtR(d.cf_r, 1)}
            </span>
          ) : null}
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
              {isOpen && (
                <>
                  <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-[14px] tabular-nums sm:grid-cols-4">
                    <Field label="giriş" value={fmtPrice(d.entry)} />
                    <Field label="hedef (TP)" value={fmtPrice(d.tp)} tone="green" />
                    <Field label="stop (SL)" value={fmtPrice(d.sl)} tone="red" />
                    <Field
                      label="çıkış"
                      value={fmtPrice(d.exit_price)}
                      tone={d.outcome === "WIN" ? "green" : d.outcome === "LOSS" ? "red" : undefined}
                    />
                    <Field label="brüt" value={fmtR(d.r)} />
                    <Field label="net (spread'li)" value={fmtR(d.r_net)} strong />
                    <Field label="spread" value={d.spread !== null ? `${d.spread}` : "—"} />
                    <Field label="ATR" value={d.atr !== null ? `${d.atr}` : "—"} />
                    <Field label="boyut" value={d.size_factor !== null ? `×${d.size_factor}` : "—"} />
                    <Field label="seans" value={d.session} />
                    <Field label="kapanış" value={hhmm(d.outcome_at)} />
                    <Field
                      label="LLM maliyeti"
                      value={d.cost_usd !== null ? `$${d.cost_usd.toFixed(2)}` : "—"}
                    />
                  </div>
                  <GeometryBar d={d} />
                  <PathTrace d={d} />
                </>
              )}
              {d.reason && (
                <p className="mt-2 leading-snug text-[14px] text-ink-2">
                  <span className="text-ink-2">gerekçe · </span>
                  {d.reason}
                </p>
              )}
              {d.management && (
                <p className="mt-1.5 leading-snug text-[14px] text-ink-2">
                  <span className="text-ink-2">yönetim planı · </span>
                  {d.management}
                </p>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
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

/** Bir günün başlığı: kaç işlem, kaç TP/SL, günün net R'ı. */
function DayHeader({
  day, rows, expanded, onToggle,
}: {
  day: string; rows: DeciderDecision[]; expanded: boolean; onToggle: () => void;
}) {
  const opens = rows.filter((r) => r.action === "OPEN");
  const wins = opens.filter((r) => r.outcome === "WIN").length;
  const losses = opens.filter((r) => r.outcome === "LOSS").length;
  const netR = opens.reduce((a, r) => a + (r.r_net ?? r.r ?? 0), 0);
  const waits = rows.length - opens.length;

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
      <span className="text-[14px] text-ink-2">
        {opens.length} işlem{waits > 0 && ` · ${waits} bekle`}
      </span>
      <span className="ml-auto flex items-center gap-2 text-[14px] tabular-nums">
        {(wins > 0 || losses > 0) && (
          <span>
            <span className="text-up">{wins} TP</span>
            <span className="mx-1 text-ink-2">/</span>
            <span className="text-down">{losses} SL</span>
          </span>
        )}
        <span className="font-semibold" style={{ color: rColor(netR) }}>
          {fmtR(netR, 2)}
        </span>
      </span>
    </button>
  );
}

export default function DeciderTradeLog({ decisions }: { decisions: DeciderDecision[] }) {
  const [only, setOnly] = useState<"OPEN" | "WAIT" | "all">("OPEN");
  const [collapsed, setCollapsed] = useState<Set<string>>(() => new Set());

  const byDay = useMemo(() => {
    const rows = decisions.filter((d) => (only === "all" ? true : d.action === only));
    const map = new Map<string, DeciderDecision[]>();
    for (const r of rows) {
      const list = map.get(r.day);
      if (list) list.push(r);
      else map.set(r.day, [r]);
    }
    // Gün içi kronoloji: en yeni işlem üstte (liste zaten ts desc gelir).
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
        {([["OPEN", "işlemler"], ["WAIT", "bekle"], ["all", "Hepsi"]] as const).map(([k, label]) => (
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
        <p className="py-6 text-center text-[14px] text-ink-2">Bu filtrede karar yok.</p>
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
                    <TradeRow key={`${r.ts}-${i}`} d={r} />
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
