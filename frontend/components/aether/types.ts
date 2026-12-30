// Open string type so ANY newly added symbol works automatically without UI rewrites
export type CanonicalSymbol = string;

export type AetherTimeframe = "5m" | "15m" | "30m" | "1h" | "4h" | "1d";

export interface AssetClassCalibration {
  smc_min_displacement_atr?: number;
  smc_max_distance_atr?: number;
  sr_swing_window?: number;
  sr_cluster_atr_mult?: number;
  sr_zone_band_atr?: number;
  fibo_lookback_mult?: number;
  mp_lookback_bars?: number;
  harmonic_dev_mult?: number;
  channel_lookback_mult?: number;
  confluence_tol_atr?: number;
  signal_sl_atr?: number;
  signal_tp1_atr?: number;
  signal_tp2_atr?: number;
}

export interface SymbolRegistryItem {
  symbol: string;
  label: string;
  full_name: string;
  asset_class: string;
  decimals: number;
  threshold_pct: number;
  has_gex: boolean;
  news_aliases?: string[];
  calibration?: AssetClassCalibration;
}

export type ChartType =
  | "candles"
  | "heikin"
  | "hollow"
  | "area"
  | "line"
  | "bars"
  | "baseline";

export type SplitMode = "single" | "mtf" | "cross";

export type LayerKey =
  | "smc_ob"
  | "smc_struct"
  | "harmonic"
  | "sr_fakeout"
  | "hist_sr"
  | "fibo"
  | "channel"
  | "timemachine"
  | "profile_gex"
  | "confluence"
  | "signals_ema"
  | "news_pins";

export type LayerState = Record<LayerKey, boolean>;

export interface AetherCandle {
  timestamp: number; // unix ms
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface OrderBlockItem {
  type: "bull" | "bear";
  startIdx: number;
  top: number;
  bottom: number;
  score: number;
  mitigated?: boolean;
  label: string;
}

export interface FvgItem {
  type: "bull" | "bear";
  startIdx: number;
  endIdx: number;
  top: number;
  bottom: number;
  label: string;
}

export interface StructureBreakItem {
  kind: "BOS" | "CHoCH";
  dir: "bull" | "bear";
  fromIdx: number;
  toIdx: number;
  price: number;
}

export interface SrZoneItem {
  type: "support" | "resistance" | "pivot";
  price: number;
  band: number;
  touches: number;
  fakeoutTag?: string;
  isHistorical?: boolean;
  originIdx?: number;
  ageBars?: number;
}

export interface HarmonicOverlay {
  name: string;
  name_tr?: string;
  dir: "bull" | "bear";
  confidence: number;
  status?: string;
  points: { tag: string; i: number; p: number; projected?: boolean }[];
  ratios: { a: number; b: number; txt: string }[];
}

export interface FiboLevel {
  ratio: number;
  price: number;
}

export interface TrendChannelOverlay {
  startIdx: number;
  endIdx: number;
  slope: number;
  intercept: number;
  dev: number;
  r2: number;
  span?: number;
  containment?: number;
  positionPct?: number;
  upperNow?: number;
  midNow?: number;
  lowerNow?: number;
  isManual?: boolean;
  method?: "pivot_high" | "pivot_low" | "joint_ols" | "adaptive_lr" | "fallback_lr";
  upperTouches?: number[];
  lowerTouches?: number[];
}

export interface MarketProfileOverlay {
  bins: number[];
  minP: number;
  binSize: number;
  maxVol: number;
  poc: number;
  vah: number;
  val: number;
}

export interface GexWallsOverlay {
  callWall: number;
  gammaFlip: number;
  putWall: number;
}

export interface TimeMachineVolRegime {
  multiplier: number;
  slowMultiplier?: number;
  label: string;
  labelTr: string;
  labelEn: string;
}

export interface TimeMachineOverlay {
  p95: number;
  p75: number;
  p50: number;
  p25: number;
  p05: number;
  horizonLabel?: string;
  bands?: number[][];
  volRegime?: TimeMachineVolRegime;
}

export interface ConfluenceZone {
  price_center: number;
  price_low: number;
  price_high: number;
  layers: string[];
  layer_count: number;
  strength: number;
  bias: "bull" | "bear" | "neutral";
}

export interface LiveSignalLadder {
  dir: "BUY" | "SELL";
  model: string;
  entryIdx: number;
  entry: number;
  sl: number;
  tp1: number;
  tp2: number;
}

export interface NewsMarkerItem {
  id: string;
  headline_tr: string;
  headline_en: string;
  source: string;
  latency_s?: number | null;
  timestamp_ms: number | null;
  symbols: string[];
  affects_current: boolean;
  candle_index: number | null;
  status: "permanent" | "confirmed" | "pending" | "info";
  direction: "up" | "down" | "neutral";
  news_tone?: "positive" | "negative" | "neutral";
  move_pct: number;
  threshold_pct: number;
  score: number;
  reasoning_tr: string;
  reasoning_en: string;
}

export interface AetherBundleResponse {
  symbol: string;
  profile?: SymbolRegistryItem;
  timeframe: string;
  timeframe_config?: {
    minutes: number;
    swing_period: number;
    channel_lookback: number;
    fibo_lookback: number;
    tm_horizon_bars: number;
    tm_horizon_label: string;
  };
  is_live?: boolean;
  generated_at: string;
  threshold_pct: number;
  atr: number;
  trend?: string;
  candles: AetherCandle[];
  /** Oluşmakta olan mum(lar). through: içerdiği son dakikanın bitişi (ms) */
  forming?: (AetherCandle & { through?: number })[];
  smc: {
    order_blocks: any[];
    fvgs: any[];
    structures: any[];
  };
  patterns?: {
    harmonic: HarmonicOverlay | null;
    classic: { name: string; name_tr?: string; dir: "bull" | "bear"; confidence: number } | null;
    total_detected: number;
  };
  support_resistance: any[];
  historical_sr?: any[];
  analysis_windows?: Record<string, number | string>;
  fakeout: any;
  fibonacci: {
    start_index?: number;
    impulse?: string | null;
    levels: { ratio: number | string; price: number; kind: string }[];
  };
  market_profile: MarketProfileOverlay | null;
  trend_channel?: TrendChannelOverlay | null;
  time_machine: any;
  gex: {
    call_wall?: number;
    put_wall?: number;
    gamma_flip?: number;
  } | null;
  confluence_zones: ConfluenceZone[];
  news: {
    matched_markers: NewsMarkerItem[];
    all_items: NewsMarkerItem[];
  };
}

export interface SavedWorkspaceProfile {
  id: string;
  name: string;
  chartType: ChartType;
  layers: LayerState;
}

export interface MarkerScreenCoord {
  id: string;
  candleIdx: number;
  x: number;
  y: number;
  r: number;
}

export interface AlertDraft {
  symbol: CanonicalSymbol;
  price: number;
  kind: "above" | "below";
  label: string;
}
