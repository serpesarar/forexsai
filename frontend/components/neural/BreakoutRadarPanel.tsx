"use client";

/**
 * Kırılım paneli. Backend: GET /api/fakeout/assess/{symbol}.
 * Dedektörün kullandığı 5 dakikalık mumlar üzerinde en yakın seviyeler ve
 * kırılırsa kalıcı olma olasılığı. Ön tahmin "şimdi kırılsa" diye etiketlenir.
 */

import { useEffect, useMemo, useState } from "react";
import { buildApiUrl } from "@/lib/api/base";
import { useNeuralLocale } from "@/components/neural/i18n";
import { formatNumber, formatQuote, wholePercent } from "@/lib/market/format";
import { DirIcon } from "./panels";
import ShadowAccuracyCard from "@/components/neural/ShadowAccuracyCard";

// ── Tipler (backend sözleşmesi) ────────────────────────────────────────────

interface LevelInfo {
  price: number;
  touches: number;
  age_bars: number;
  attempts: number;
  distance_points: number;
  distance_atr: number;
  distance_pct: number;
}

interface LevelsSnapshot {
  price: number;
  atr: number;
  resistance: LevelInfo | null;
  support: LevelInfo | null;
  channel?: { upper: number; lower: number; slope_atr_per_bar: number; r2: number };
}

/** Dedektörün etiketlediği iki-hedef yarışı: giriş = kırılım barının kapanışı, oranlar sembole özel. */
interface Race { entry: number; atr: number; target: number; stop: number; tp_atr: number; sl_atr: number; state: string }

interface SideForecast {
  level_kind: string;
  level_price: number;
  /** Fiyat bu sınırı zaten geçti; tahmin alanları gelmez. */
  already_beyond?: boolean;
  distance_points?: number | null;
  distance_atr?: number | null;
  distance_pct?: number | null;
  breakout_score?: number | null;
  fake_probability?: number;
  genuine_probability?: number;
}

interface Candle { o: number; h: number; l: number; c: number }

interface DetectorOut {
  call: "fake" | "genuine" | "abstain" | "pending_next_bar";
  stage?: "pending" | "confirm_bar" | "wave_k2" | "resolved_observed";
  p_fake?: number | null;
  oos?: { fake_call?: { precision: number }; genuine_call?: { precision: number } };
}

interface Confirmation {
  next_bar_confirm: boolean | null;
  retest: "hold" | "fail" | "none" | "pending";
}

interface Assessment {
  status: "assessed" | "no_breakout" | "no_rules" | "unavailable";
  levels?: LevelsSnapshot;
  pre_forecast?: { up: SideForecast | null; down: SideForecast | null };
  candles?: Candle[];
  breakout?: {
    direction: "up" | "down"; level_kind: string; level_price: number;
    bars_ago: number; touches: number; bar_offset_from_end?: number;
  };
  breakout_score?: number | null;
  genuine_probability?: number | null;
  fake_probability?: number;
  recommendation?: "fade_candidate" | "avoid_breakout_direction" | "neutral_no_trade" | "breakout_leaning_genuine";
  detector?: DetectorOut | null;
  confirmation?: Confirmation;
  matched_rules?: { rule: string; pooled_fake_rate: number }[];
  base_fake_rate?: number;
  race?: Race;
  /** false → dedektör bu sembolde %70/%70 çıtasını geçmedi. */
  detector_verified?: boolean;
  note?: string;
}

/** Yalnız önünde kırılacak bir sınır olan taraf tahmin taşır. */
const openSide = (fc?: SideForecast | null): SideForecast | null => (fc && !fc.already_beyond ? fc : null);

const POLL_MS = 45_000;

/** Ölçülmüş isabet varsa yazılır; yoksa yüzde uydurulmaz. */
const oosText = (c: { precision: number } | undefined, L: (tr: string, en: string) => string) =>
  c ? L(`; bağımsız denemede ${wholePercent(c.precision)} tuttu`, `; it was right ${wholePercent(c.precision)} of the time in testing`) : "";

// ── Gerçek mum grafiği + seviye/hedef katmanları ───────────────────────────

interface ChartLabel { y: number; color: string; text: string }
const LABEL_GAP = 14;

/** Yazıları üst üste bindirmeden dizer; `tagY` verilirse canlı fiyat etiketinin yerini de boş bırakır. */
function spreadLabels(labels: ChartLabel[], tagY: number | null, min: number, max: number): ChartLabel[] {
  const sorted = [...labels].sort((a, b) => a.y - b.y);
  const stack = (list: ChartLabel[], from: number, to: number) => {
    const out: ChartLabel[] = [];
    list.forEach((l) => out.push({ ...l, y: Math.max(l.y, out.length ? out[out.length - 1].y + LABEL_GAP : from) }));
    let limit = to;
    for (let i = out.length - 1; i >= 0; i--) { out[i].y = Math.min(out[i].y, limit); limit = out[i].y - LABEL_GAP; }
    return out;
  };
  if (tagY === null) return stack(sorted, min, max);
  const room = (space: number) => Math.max(0, Math.floor(space / LABEL_GAP) + 1);
  const top = tagY - LABEL_GAP - 2, bottom = tagY + LABEL_GAP + 2;
  const wanted = sorted.filter((l) => l.y < tagY).length;
  const above = Math.max(Math.min(wanted, room(top - min)), sorted.length - room(max - bottom));
  return [...stack(sorted.slice(0, above), min, top), ...stack(sorted.slice(above), bottom, max)];
}

function CandleRadarChart({ data }: { data: Assessment }) {
  const { L } = useNeuralLocale();
  const candles = data.candles ?? [];
  const lv = data.levels!;
  const bo = data.status === "assessed" ? data.breakout : undefined;
  const race = bo ? data.race : undefined;
  const W = 360, H = 252, PADL = 8, PADR = 88, PADT = 12, PADB = 12;
  const plotW = W - PADL - PADR, plotH = H - PADT - PADB;

  const dom = useMemo(() => {
    const ps: number[] = [];
    candles.forEach((k) => { ps.push(k.h, k.l); });
    if (lv.resistance) ps.push(lv.resistance.price);
    if (lv.support) ps.push(lv.support.price);
    if (lv.channel) {
      const drift = lv.channel.slope_atr_per_bar * lv.atr * Math.max(0, candles.length - 1);
      ps.push(lv.channel.upper, lv.channel.lower, lv.channel.upper - drift, lv.channel.lower - drift);
    }
    if (bo) ps.push(bo.level_price);
    if (bo && race) ps.push(race.target, race.stop);
    const lo = Math.min(...ps), hi = Math.max(...ps);
    const pad = (hi - lo) * 0.06 || 1;
    return { lo: lo - pad, hi: hi + pad };
  }, [candles, lv, bo, race]);

  const y = (p: number) => PADT + (1 - (p - dom.lo) / (dom.hi - dom.lo)) * plotH;
  const n = Math.max(candles.length, 1);
  const step = plotW / n;
  const cw = Math.max(2, step * 0.62);
  const x = (i: number) => PADL + i * step + step / 2;

  const fmt = (p: number) => (lv.price > 500 ? formatNumber(p, 0) : formatNumber(p, 2));
  const last = candles[candles.length - 1];
  const lastY = last ? y(last.c) : y(lv.price);
  const boIdx = bo ? candles.length - 1 - (bo.bar_offset_from_end ?? bo.bars_ago) : -1;

  const LevelLine = ({ p, color }: { p: number; color: string }) => (
    <line x1={PADL} x2={W - PADR + 4} y1={y(p)} y2={y(p)} stroke={color} strokeWidth="1.1" strokeOpacity="0.75" />
  );

  const dirUp = bo?.direction === "up";
  const tpPrice = race?.target ?? null;
  const slPrice = race?.stop ?? null;

  // Kanal eğimlidir: sınırlar SON bardaki değerlerdir, geriye doğru eğimle uzatılır
  const channelLine = (edge: number) => {
    const slope = (lv.channel?.slope_atr_per_bar ?? 0) * lv.atr;
    return { x1: x(0), y1: y(edge - slope * (n - 1)), x2: x(n - 1), y2: y(edge) };
  };

  // Kırılan seviye işareti FİYAT eşleşmesiyle konur (2026-07-20 denetim fix'i:
  // yalnız kind eşleşmesi, güncel en-yakın seviyeyi yanlışlıkla ⚡'liyordu —
  // kırılan seviye artık snapshot'ta olmayabilir, ayrıca amber çizgiyle çizilir).
  const isBrokenAt = (p: number) => !!bo && Math.abs(p - bo.level_price) < lv.atr * 0.15;
  const BROKEN_KIND: Record<string, [string, string]> = {
    resistance: ["Kırılan direnç", "Broken resistance"],
    support: ["Kırılan destek", "Broken support"],
    channel_upper: ["Kırılan üst sınır", "Broken upper edge"],
    channel_lower: ["Kırılan alt sınır", "Broken lower edge"],
  };

  const names: ChartLabel[] = [], prices: ChartLabel[] = [];
  const mark = (p: number, color: string, name: string, nameY = y(p) - 4) => {
    names.push({ y: nameY, color, text: name });
    prices.push({ y: y(p), color, text: fmt(p) });
  };
  if (lv.channel) {
    if (!isBrokenAt(lv.channel.upper)) mark(lv.channel.upper, "#C084FC", L("Üst sınır", "Upper edge"), channelLine(lv.channel.upper).y1 - 5);
    if (!isBrokenAt(lv.channel.lower)) mark(lv.channel.lower, "#C084FC", L("Alt sınır", "Lower edge"), channelLine(lv.channel.lower).y1 + 14);
  }
  if (lv.resistance && !isBrokenAt(lv.resistance.price)) mark(lv.resistance.price, "#F87171", L("Direnç", "Resistance"));
  if (lv.support && !isBrokenAt(lv.support.price)) mark(lv.support.price, "#34D399", L("Destek", "Support"));
  if (bo) mark(bo.level_price, "#FBBF24", L(...(BROKEN_KIND[bo.level_kind] ?? ["Kırılan seviye", "Broken level"])));
  if (tpPrice !== null) prices.push({ y: y(tpPrice), color: "#34D399", text: `${L("Gerçek", "Real")} ${fmt(tpPrice)}` });
  if (slPrice !== null) prices.push({ y: y(slPrice), color: "#F87171", text: `${L("Sahte", "False")} ${fmt(slPrice)}` });

  return (
    <div className="mx-auto max-w-[520px]">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full">
        <defs>
          <linearGradient id="brp-tp" x1="0" y1={dirUp ? "1" : "0"} x2="0" y2={dirUp ? "0" : "1"}>
            <stop offset="0" stopColor="#34D399" stopOpacity="0" />
            <stop offset="1" stopColor="#34D399" stopOpacity="0.14" />
          </linearGradient>
          <linearGradient id="brp-sl" x1="0" y1={dirUp ? "0" : "1"} x2="0" y2={dirUp ? "1" : "0"}>
            <stop offset="0" stopColor="#F87171" stopOpacity="0" />
            <stop offset="1" stopColor="#F87171" stopOpacity="0.14" />
          </linearGradient>
        </defs>

        {/* ızgara */}
        {[0.2, 0.4, 0.6, 0.8].map((f) => (
          <line key={f} x1={PADL} x2={W - PADR + 4} y1={PADT + f * plotH} y2={PADT + f * plotH}
            stroke="rgba(255,255,255,0.04)" strokeWidth="1" />
        ))}

        {/* kanal bandı */}
        {lv.channel && (
          <g>
            {(() => {
              const up = channelLine(lv.channel.upper), low = channelLine(lv.channel.lower);
              return <polygon fill="#C084FC" fillOpacity="0.06"
                points={`${up.x1},${up.y1} ${up.x2},${up.y2} ${low.x2},${low.y2} ${low.x1},${low.y1}`} />;
            })()}
            {[lv.channel.upper, lv.channel.lower].map((edge, i) => {
              const ln = channelLine(edge);
              return (
                <g key={i}>
                  <line {...ln} stroke="#C084FC" strokeWidth={isBrokenAt(edge) ? 2.2 : 1.1} strokeDasharray="5 4" />
                </g>
              );
            })}
          </g>
        )}

        {/* canlı kırılımda: KIRILAN SEVİYE (amber) */}
        {bo && (
          <g>
            <line x1={PADL} x2={W - PADR + 4} y1={y(bo.level_price)} y2={y(bo.level_price)}
              stroke="#FBBF24" strokeWidth="1.8" />
          </g>
        )}

        {/* yarış: kırılım barının kapanışından hedef/stop (dedektörün etiketiyle aynı) */}
        {race && tpPrice !== null && slPrice !== null && (
          <g>
            <rect x={PADL} width={plotW + 4}
              y={Math.min(y(tpPrice), y(race.entry))}
              height={Math.abs(y(tpPrice) - y(race.entry))} fill="url(#brp-tp)" />
            <rect x={PADL} width={plotW + 4}
              y={Math.min(y(slPrice), y(race.entry))}
              height={Math.abs(y(slPrice) - y(race.entry))} fill="url(#brp-sl)" />
            <line x1={PADL} x2={W - PADR + 4} y1={y(tpPrice)} y2={y(tpPrice)}
              stroke="#34D399" strokeWidth="1.2" strokeDasharray="2 3" strokeOpacity="0.9" />
            <line x1={PADL} x2={W - PADR + 4} y1={y(slPrice)} y2={y(slPrice)}
              stroke="#F87171" strokeWidth="1.2" strokeDasharray="2 3" strokeOpacity="0.9" />
          </g>
        )}

        {/* S/R seviyeleri */}
        {lv.resistance && !isBrokenAt(lv.resistance.price) && <LevelLine p={lv.resistance.price} color="#F87171" />}
        {lv.support && !isBrokenAt(lv.support.price) && <LevelLine p={lv.support.price} color="#34D399" />}

        {/* mumlar */}
        {candles.map((k, i) => {
          const up = k.c >= k.o;
          const col = up ? "#34D399" : "#F87171";
          const bodyT = y(Math.max(k.o, k.c)), bodyB = y(Math.min(k.o, k.c));
          const isBo = i === boIdx;
          return (
            <g key={i}>
              <line x1={x(i)} x2={x(i)} y1={y(k.h)} y2={y(k.l)} stroke={col} strokeWidth="1" />
              <rect x={x(i) - cw / 2} width={cw} y={bodyT}
                height={Math.max(1.2, bodyB - bodyT)} fill={col} rx="0.8"
                stroke={isBo ? "#FBBF24" : "none"} strokeWidth={isBo ? 1.4 : 0} />
              {isBo && (
                <circle cx={x(i)} cy={dirUp ? y(k.h) - 7 : y(k.l) + 7} r="3" fill="#FBBF24" />
              )}
            </g>
          );
        })}

        {/* yazılar mumların üstünde, koyu çerçeveyle: hangi mumun önüne gelirse gelsin okunur */}
        {spreadLabels(names, null, PADT, H - 6).map((n) => (
          <text key={n.text} x={PADL + 3} y={n.y} fontSize="12" fontWeight="600" fill={n.color} stroke="#0B1020" strokeWidth="3.5" strokeLinejoin="round" paintOrder="stroke">{n.text}</text>
        ))}
        {spreadLabels(prices, lastY, PADT, H - 6).map((n) => (
          <text key={n.text} x={W - 4} y={n.y + 4} fontSize="12" fill={n.color} textAnchor="end">{n.text}</text>
        ))}

        {/* canlı fiyat çizgisi + etiket */}
        <line x1={PADL} x2={W - PADR + 4} y1={lastY} y2={lastY} stroke="#F4F8FF"
          strokeWidth="1.3" strokeDasharray="4 3" />
        <rect x={W - PADR + 6} y={lastY - 8} width={PADR - 8} height={17} rx="8.5"
          fill="#F4F8FF" />
        <text x={W - PADR + 6 + (PADR - 8) / 2} y={lastY + 4.5} textAnchor="middle" fontSize="12"
          fontWeight="700" fill="#04060C">
          {fmt(last ? last.c : lv.price)}
        </text>
      </svg>

    </div>
  );
}

function DistanceRow({ side, fc }: { side: "up" | "down"; fc: SideForecast }) {
  const { L } = useNeuralLocale();
  const kind = fc.level_kind.startsWith("channel")
    ? side === "up" ? L("Üst sınır", "Upper edge") : L("Alt sınır", "Lower edge")
    : side === "up" ? L("Direnç", "Resistance") : L("Destek", "Support");
  const genuine = Math.round(fc.genuine_probability ?? 0);
  const near = Math.abs(fc.distance_atr ?? 9) <= 0.5;
  return (
    <div className="rounded-2xl bg-raised p-4">
      <p className="flex items-baseline justify-between gap-3">
        <span className="font-semibold">
          {kind} <span className="tabular-nums">{formatQuote(fc.level_price)}</span>
        </span>
        {!fc.already_beyond && (
          <span className={`text-sm tabular-nums ${near ? "font-semibold text-warn" : "text-ink-2"}`}>
            {near ? L("çok yakın", "very close") : L(`${formatQuote(Math.abs(fc.distance_points ?? 0))} puan uzakta`, `${formatQuote(Math.abs(fc.distance_points ?? 0))} points away`)}
          </span>
        )}
      </p>
      <p className="mt-1 text-[15px] text-ink-2">
        {fc.already_beyond
          ? L("Fiyat burayı çoktan geçti.", "Price is already past this.")
          : L(`Şimdi kırılsa, ${wholePercent(genuine)} olasılıkla kalıcı olur.`, `If it broke now, there's a ${wholePercent(genuine)} chance the move would hold.`)}
      </p>
    </div>
  );
}

// ── Ana bileşen ────────────────────────────────────────────────────────────

export default function BreakoutRadarPanel({ symbol }: { symbol: string }) {
  const { L } = useNeuralLocale();
  const [data, setData] = useState<Assessment | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const ctrl = new AbortController();
        const t = setTimeout(() => ctrl.abort(), 12_000);
        const res = await fetch(buildApiUrl(`/api/fakeout/assess/${symbol}`), { signal: ctrl.signal });
        clearTimeout(t);
        if (!res.ok) throw new Error(String(res.status));
        const json = (await res.json()) as Assessment;
        if (alive) { setData(json); setError(false); }
      } catch { if (alive) setError(true); }
    };
    load();
    const id = setInterval(load, POLL_MS);
    return () => { alive = false; clearInterval(id); };
  }, [symbol]);

  const live = data?.status === "assessed";
  const armedSide: "up" | "down" = useMemo(() => {
    if (live && data?.breakout) return data.breakout.direction;
    const up = openSide(data?.pre_forecast?.up), dn = openSide(data?.pre_forecast?.down);
    if (up && dn) return Math.abs(up.distance_atr ?? 9) <= Math.abs(dn.distance_atr ?? 9) ? "up" : "down";
    return up ? "up" : "down";
  }, [data, live]);

  if (!data && !error) {
    return (
      <div className="space-y-3 animate-pulse">
        <div className="h-52 rounded-2xl bg-white/[0.04]" />
        <div className="grid grid-cols-2 gap-3">
          <div className="h-28 rounded-2xl bg-white/[0.03]" />
          <div className="h-28 rounded-2xl bg-white/[0.03]" />
        </div>
      </div>
    );
  }
  if (error || !data || data.status === "unavailable") {
    return <p className="text-[15px] text-ink-2">{L("Bu bilgiye şu an ulaşamıyoruz.", "We can't reach this right now.")}</p>;
  }
  if (data.status === "no_rules") {
    return <p className="text-[15px] text-ink-2">{L("Bu piyasa için henüz denenmiş bir kural yok.", "There are no tested rules for this market yet.")}</p>;
  }
  if (!data.levels) {
    return <p className="text-[15px] text-ink-2">{L("Seviyeler hesaplanıyor…", "Working out the levels…")}</p>;
  }

  const fc = live
    ? { genuine: data.genuine_probability ?? (100 - (data.fake_probability ?? 66)), fake: data.fake_probability ?? 66 }
    : (() => {
        const side = openSide(data.pre_forecast?.[armedSide]);
        return { genuine: side?.genuine_probability ?? 100 - (data.base_fake_rate ?? 66), fake: side?.fake_probability ?? data.base_fake_rate ?? 66 };
      })();

  const REC_TEXT: Record<string, [string, string]> = {
    fade_candidate: ["Aşırı bir hareket; geri dönme işaretleri var.", "An exhausted move, with signs it may reverse."],
    avoid_breakout_direction: ["Kırılım zayıf görünüyor.", "The break looks weak."],
    neutral_no_trade: ["Henüz belli değil.", "It's not clear yet."],
    breakout_leaning_genuine: ["Kalıcı olmaya yakın, ama tek başına yeterli bir işaret değil.", "It leans towards holding, though that isn't enough on its own."],
  };
  const conf = data.confirmation;
  const det = data.detector;
  const facts = [
    det?.call === "pending_next_bar" && L("Kesinleşmesi için bir sonraki 5 dakikalık mum bekleniyor.", "Waiting for the next 5-minute candle to confirm."),
    det?.call === "fake" && (det.stage === "resolved_observed" ? L("Sonuçlandı: sahte çıktı.", "Resolved: it was a false break.") : L(`Dedektör sahte diyor${oosText(det.oos?.fake_call, L)}.`, `The detector calls it false${oosText(det.oos?.fake_call, L)}.`)),
    det?.call === "genuine" && (det.stage === "resolved_observed" ? L("Sonuçlandı: gerçek çıktı.", "Resolved: it was a real break.") : L(`Dedektör gerçek diyor${oosText(det.oos?.genuine_call, L)}.`, `The detector calls it real${oosText(det.oos?.genuine_call, L)}.`)),
    det?.call === "abstain" && L("Dedektör karar veremedi.", "The detector couldn't decide."),
    conf?.next_bar_confirm === true && L("Sonraki mum doğruladı.", "The next candle confirmed it."),
    conf?.next_bar_confirm === false && L("Sonraki mum doğrulamadı.", "The next candle didn't confirm it."),
    conf?.retest === "hold" && L("Fiyat seviyeye dönüp tutundu.", "Price came back to the level and held."),
    conf?.retest === "fail" && L("Fiyat seviyenin gerisine düştü.", "Price fell back through the level."),
  ].filter(Boolean) as string[];

  return (
    <div className="space-y-4">
      {live && data.breakout ? (
        <div className="rounded-2xl bg-overlay p-4">
          <p className="flex items-center gap-2 text-lg font-semibold">
            <DirIcon dir={data.breakout.direction === "up" ? "BUY" : "SELL"} size={24} />
            {data.breakout.direction === "up" ? L("Fiyat yukarı kırdı", "Price broke upwards") : L("Fiyat aşağı kırdı", "Price broke downwards")}
          </p>
          <p className="mt-1 text-[15px]">{L(...REC_TEXT[data.recommendation ?? "neutral_no_trade"])} {L(`Kalıcı olma olasılığı ${wholePercent(fc.genuine)}.`, `Chance of holding: ${wholePercent(fc.genuine)}.`)}</p>
          {facts.length > 0 && <p className="mt-1 text-[15px] text-ink-2">{facts.join(" ")}</p>}
        </div>
      ) : (
        <p className="text-[15px] text-ink-2">{L("Şu an bir kırılım yok. En yakın iki seviye izleniyor.", "Nothing is breaking right now. The two nearest levels are being watched.")}</p>
      )}

      {data.candles && data.candles.length > 5 && <CandleRadarChart data={data} />}

      <div className="space-y-2">
        {data.pre_forecast?.up && <DistanceRow side="up" fc={data.pre_forecast.up} />}
        {data.pre_forecast?.down && <DistanceRow side="down" fc={data.pre_forecast.down} />}
      </div>

      {data.detector_verified === false && (
        <p className="text-[15px] text-warn">{L("Bu tahminler bu piyasada bağımsız denemede %70 isabeti geçemedi; temkinli oku.", "On this market these forecasts missed 70% accuracy in independent testing, so read them with caution.")}</p>
      )}

      <div className="border-t border-line/10 pt-5">
        <ShadowAccuracyCard symbol={symbol} sources={["fakeout"]} />
      </div>
    </div>
  );
}
