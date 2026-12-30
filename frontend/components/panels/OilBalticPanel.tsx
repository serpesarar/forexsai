"use client";

/** Petrol tankerleri: limanlarda ve boğazlarda kaç gemi var, fiyat ne yapıyor. Hesapların tamamı "Ayrıntılar" altında. */
import { useQuery } from "@tanstack/react-query";
import { Ship } from "lucide-react";
import Link from "next/link";
import { useCallback } from "react";

import { type LFn, useNeuralLocale } from "@/components/neural/i18n";
import { Details, LoadingRows, Panel, SECONDARY, StateMessage } from "@/components/ui/PageShell";
import { buildApiUrl } from "@/lib/api/base";
import { formatNumber } from "@/lib/market/format";
import { formatPercent } from "@/lib/market/names";
import OilShipMap, { type Chokepoint, type MapboxGuard, type Tanker } from "./OilShipMap";

interface SourceHealthItem {
  name: string;
  status: string;
  mode: string;
  note: string;
}

interface TradeRecommendation {
  direction: string;
  instrument: string;
  entry: number | null;
  stop_loss: number | null;
  target: number | null;
  risk_reward: number | null;
  confidence: number;
  rationale: string;
}

interface OilBalticResponse {
  available: boolean;
  error?: string;
  generated_at?: string;
  price?: {
    current: number;
    change_4h_pct: number;
    change_1d_pct: number;
    change_5d_pct: number;
    change_20d_pct: number;
    atr_pct: number;
  };
  signal?: {
    market_regime: string;
    recession_probability: number;
    oil_bias: "bullish" | "bearish" | "neutral";
    confidence: number;
    time_horizon: string;
    summary: string;
    physical_score: number;
  };
  baltic?: {
    bdti_proxy: number;
    bcti_proxy: number;
    bcti_weakness: number;
    td3c_proxy: number;
    dirty_clean_spread: number;
    status: string;
    bdti_value?: number | null;
    bcti_value?: number | null;
    td3c_value?: number | null;
    bdti_change_percent?: number | null;
    bcti_change_percent?: number | null;
    td3c_change_percent?: number | null;
    source_mode?: string;
    td3c_source_mode?: string;
  };
  storage?: {
    floating_storage_proxy: number;
    contango_pressure: number;
    backwardation_pressure: number;
    inventory_actual: number | null;
    inventory_estimate: number | null;
    status: string;
    floating_storage_vessels?: number;
    floating_storage_mm_bbl?: number;
    source_mode?: string;
  };
  demand?: {
    refinery_stress: number;
    crack_spread_proxy: number;
    gasoline_demand_proxy: number;
    status: string;
  };
  regime?: {
    type: string;
    adx: number;
    atr_ratio: number;
    session: string;
    swing_structure: string;
    min_rr: number;
    allowed_directions: string[];
  };
  trade_recommendation?: TradeRecommendation;
  key_levels?: Record<string, number>;
  chokepoints?: Chokepoint[];
  tankers?: Tanker[];
  mapbox_guard?: MapboxGuard;
  source_health?: SourceHealthItem[];
  terminal_log?: string[];
  algorithm_notes?: string[];
  oil_engine?: {
    direction?: string;
    signal_type?: string;
    confidence?: number;
    composite_score?: number;
    reasons?: string[];
    risks?: string[];
    modifiers?: string[];
    macro?: {
      dxy_change?: number;
      correlation?: number;
      geo_override?: boolean;
    };
    temporal?: {
      is_eia_day?: boolean;
      is_rollover_zone?: boolean;
    };
  };
}

const ENDPOINT = "/api/panel/oil-baltic-intelligence";
const REFRESH_MS = 60_000;
const SHIPS_PER_ICON = 50;
/** Baltık navlun endeksleri yüzlerle, binlerle ölçülür; bunun altı kaynağın yanlış okunduğunu gösterir. */
const MIN_PLAUSIBLE_INDEX = 100;

type Bi = [tr: string, en: string];
const PORT: Record<string, { name: Bi; why: Bi }> = {
  hormuz: { name: ["Hürmüz Boğazı", "Strait of Hormuz"], why: ["Körfez petrolü dünyaya buradan çıkar.", "Gulf oil leaves for the world through here."] },
  singapore: { name: ["Singapur", "Singapore"], why: ["Asya'ya giden petrolün durağı.", "The stopover for oil heading to Asia."] },
  us_gulf: { name: ["ABD Körfezi", "US Gulf"], why: ["Amerikan petrolünün yüklendiği kıyı.", "The coast where American oil is loaded."] },
  rotterdam: { name: ["Rotterdam", "Rotterdam"], why: ["Avrupa'nın en büyük petrol limanı.", "Europe's biggest oil port."] },
};
const SOURCE_STATUS: Record<string, Bi> = { live: ["çalışıyor", "working"], proxy: ["tahmini", "estimated"], partial: ["kısmen", "partial"], planned: ["henüz yok", "not yet"], offline: ["kapalı", "offline"], error: ["sorunlu", "problem"] };

function Port({ port, name, L }: { port: Chokepoint; name: string; L: LFn }) {
  const count = port.vessel_count ?? 0;
  const icons = Math.max(count > 0 ? 1 : 0, Math.round(count / SHIPS_PER_ICON));
  const stored = port.storage_estimate_mm_bbl ?? 0;
  return (
    <li className="flex flex-col rounded-3xl bg-panel p-6">
      <h3 className="font-display !text-[22px] !font-bold">{name}</h3>
      <p className="mt-1 text-[15px] leading-6 text-ink-2">{PORT[port.id] && L(...PORT[port.id].why)}</p>
      <div className="mt-5 flex sm:min-h-[56px] flex-wrap content-end gap-1.5 text-info" aria-hidden>
        {Array.from({ length: icons }, (_, i) => <Ship key={i} size={22} />)}
      </div>
      <p className="mt-3 border-t-2 border-info/40 pt-3 text-[17px]">
        {count > 0 ? <><span className="font-display text-[28px] font-bold">{formatNumber(count, 0)}</span> {L("tanker", "tankers")}</> : L("Şu an gemi sinyali almıyoruz", "No ship signals right now")}
      </p>
      {stored > 0 && <p className="mt-1 text-[15px] leading-6 text-ink-2">{L(`Yaklaşık ${formatNumber(stored, 1)} milyon varil denizde bekliyor`, `About ${formatNumber(stored, 1)} million barrels waiting at sea`)}</p>}
    </li>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return <div className="flex items-baseline justify-between gap-4 border-b border-line/[0.08] py-2.5"><dt className="text-ink-2">{label}</dt><dd className="text-right tabular-nums">{value}</dd></div>;
}

function Workings({ data, L, tr }: { data: OilBalticResponse; L: LFn; tr: boolean }) {
  const { baltic, storage, trade_recommendation: trade, key_levels: levels, signal } = data;
  const index = (v?: number | null) => (v == null ? "—" : v < MIN_PLAUSIBLE_INDEX ? L("okunamıyor", "unreadable") : formatNumber(v, 0));
  const broken = [baltic?.bdti_value, baltic?.bcti_value].some((v) => v != null && v < MIN_PLAUSIBLE_INDEX);
  const usd = (v?: number | null) => (v == null ? "—" : `$${formatNumber(v, 2)}`);
  const side = trade?.direction === "short" ? L("düşüş", "a fall") : trade?.direction === "long" ? L("yükseliş", "a rise") : L("bekle", "wait");
  return (
    <div className="text-[15px]">
      {broken && <p className="mb-5 max-w-3xl text-[16px] leading-7 text-warn">{L("Tanker kiralama endeksleri şu an yanlış okunuyor. Aşağıdaki model sonucu bunlara da dayandığı için ona güvenme.", "The tanker freight indices are being misread right now. The model result below relies on them too, so don't trust it.")}</p>}
      <div className="grid gap-x-12 gap-y-6 md:grid-cols-2">
        <dl>
          <Row label={L("Ham petrol tankeri kiralama endeksi", "Crude tanker freight index")} value={index(baltic?.bdti_value)} />
          <Row label={L("Yakıt tankeri kiralama endeksi", "Fuel tanker freight index")} value={index(baltic?.bcti_value)} />
          <Row label={L("Depo gibi bekleyen gemi", "Ships used as storage")} value={formatNumber(storage?.floating_storage_vessels ?? 0, 0)} />
          <Row label={L("Denizde bekleyen petrol", "Oil waiting at sea")} value={L(`${formatNumber(storage?.floating_storage_mm_bbl ?? 0, 1)} milyon varil`, `${formatNumber(storage?.floating_storage_mm_bbl ?? 0, 1)}m barrels`)} />
        </dl>
        <dl>
          <Row label={L("Modelin beklediği yön", "What the model expects")} value={side} />
          <Row label={L("Ne kadar emin?", "How sure?")} value={signal ? formatPercent(signal.confidence, tr) : "—"} />
          <Row label={L("Hesaptaki giriş, hedef, stop", "Entry, target, stop used")} value={`${usd(trade?.entry)} · ${usd(trade?.target)} · ${usd(trade?.stop_loss)}`} />
          <Row label={L("Ortalama işlem fiyatı (VWAP)", "Average traded price (VWAP)")} value={usd(levels?.vwap)} />
        </dl>
      </div>
      <p className="mt-6 font-medium">{L("Kaynaklar", "Sources")}</p>
      <ul className="mt-1 flex flex-wrap gap-x-6 gap-y-1 text-ink-2">{(data.source_health ?? []).map((s) => <li key={s.name}><span lang="en">{s.name}</span>: {SOURCE_STATUS[s.status] ? L(...SOURCE_STATUS[s.status]) : s.status}</li>)}</ul>
    </div>
  );
}

export default function OilBalticPanel() {
  const { L, locale } = useNeuralLocale();
  const tr = locale === "tr";
  const { data, isLoading, error } = useQuery<OilBalticResponse>({
    queryKey: ["oil-ships"],
    queryFn: async () => {
      const res = await fetch(buildApiUrl(ENDPOINT));
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json();
    },
    refetchInterval: REFRESH_MS,
  });
  const portName = useCallback((p: Chokepoint) => (PORT[p.id] ? PORT[p.id].name[tr ? 0 : 1] : p.label), [tr]);

  if (isLoading) return <LoadingRows />;
  if (error || !data?.available) return <StateMessage mood="worried">{L("Gemilere şu an ulaşamıyoruz. Birazdan yeniden deneyeceğiz.", "We can't reach the ships right now. We'll try again shortly.")}</StateMessage>;

  const ports = data.chokepoints ?? [];
  const total = ports.reduce((n, p) => n + (p.vessel_count ?? 0), 0);
  const change = data.price?.change_1d_pct ?? 0;
  return (
    <div className="space-y-6">
      <p className="max-w-3xl text-[20px] leading-8 md:text-[22px] md:leading-9">
        {L(`Şu an izlediğimiz noktalarda ${formatNumber(total, 0)} tanker var.`, `There are ${formatNumber(total, 0)} tankers at the places we watch.`)}{" "}
        {data.price && <>{L(`Petrolün varili $${formatNumber(data.price.current, 2)}; son bir günde`, `Oil is at $${formatNumber(data.price.current, 2)} a barrel;`)} <span className={change >= 0 ? "text-up" : "text-down"}>{L(`${formatPercent(change, tr)} ${change >= 0 ? "yükseldi" : "düştü"}`, `${change >= 0 ? "up" : "down"} ${formatPercent(change, tr)} over the past day`)}</span>.</>}
      </p>
      <OilShipMap ports={ports} tankers={data.tankers ?? []} guard={data.mapbox_guard} portName={portName} />
      <section>
        <h2 className="sr-only">{L("Limanlar ve boğazlar", "Ports and straits")}</h2>
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{ports.map((p) => <Port key={p.id} port={p} name={portName(p)} L={L} />)}</ul>
        <p className="mt-3 text-[15px] text-ink-2">{L(`Her gemi simgesi yaklaşık ${SHIPS_PER_ICON} tanker.`, `Each ship stands for about ${SHIPS_PER_ICON} tankers.`)}</p>
      </section>
      <Panel title={L("Gemiler neden önemli?", "Why do ships matter?")}>
        <div className="space-y-5 p-6 pt-3">
          <p className="max-w-3xl text-[17px] leading-7 text-ink-2">{L("Petrolün çoğu denizden taşınır. Gemiler limanlarda birikip boşaltmadan beklerse, petrol talepten fazla olabilir. Boğazlarda trafik kesilirse petrol yetişmeyebilir. Bu bir ipucu, tek başına fiyatın yönünü söylemez.", "Most oil travels by sea. When ships pile up without unloading, there may be more oil than demand. When traffic through a strait stops, oil may run short. It's a clue; on its own it doesn't tell you where the price is going.")}</p>
          <Link href="/neural/usoil" className={SECONDARY}>{L("Modeller petrol için ne diyor?", "What do the models say about oil?")}</Link>
        </div>
      </Panel>
      <Details title={L("Ayrıntılar", "The details")}><Workings data={data} L={L} tr={tr} /></Details>
    </div>
  );
}
