import type { ChartType, LayerKey } from "./types";

export type AetherLang = "tr" | "en";

export interface AetherDictionary {
  backDashboard: string;
  studioSubtitle: string;
  liveFeed: string;
  demoFallback: string;
  splitSingle: string;
  splitMtf: string;
  splitCross: string;
  alertMode: string;
  alertModeHint: string;
  exportPng: string;
  exportSuccess: string;
  simBreaking: string;
  newsBtn: string;
  presetsTitle: string;
  savedLayoutsTitle: string;
  saveLayoutPlaceholder: string;
  saveBtn: string;
  cleanAll: string;
  layersTitle: string;
  adaptiveTitle: string;
  fakeoutRadar: string;
  activePattern: string;
  reset: string;
  candleMove: string;
  threshold5m: string;
  aiScore: string;
  askDeepSeek: string;
  analyzingAi: string;
  confluenceLbl: string;
  matchedCandlesLbl: string;
  tmRangeLbl: string;
  shortcutsHint: string;
  newsHeader: string;
  scopeRelevant: string;
  scopeAll: string;
  engineLabel: string;
  legPerm: string;
  legConf: string;
  legPend: string;
  focusCandle: string;
  switchSymbol: string;
  filterAll: string;
  filterMatched: string;
  filterPermanent: string;
  filterConfirmed: string;
  statusPermanent: string;
  statusConfirmed: string;
  statusPending: string;
  statusInfo: string;
  alertModalTitle: string;
  alertPriceLbl: string;
  alertConditionLbl: string;
  alertConditionAbove: string;
  alertConditionBelow: string;
  zonesSuffix: string;
  alertNotePlaceholder: string;
  alertSubmit: string;
  alertCancel: string;
  alertCreatedOk: string;
  alertAuthWarn: string;
  profileSaved: string;
  profileLoaded: string;
  simStarted: string;
  noNewsFound: string;
  syncedCrosshair: string;
  toggleLayers: string;
  focusMode: string;
  exitFocusMode: string;
  themeMatteDark: string;
  themeMatteLight: string;
  searchInstruments: string;
  allMarketsBtn: string;
  catAll: string;
  catFavorites: string;
  catIndices: string;
  catFx: string;
  catCrypto: string;
  catCommodities: string;
  pinFavorite: string;
  unpinFavorite: string;
  noInstrumentMatch: string;
  presets: {
    smc: string;
    harmonic: string;
    macro: string;
    full: string;
  };
  chartTypes: Record<ChartType, { short: string; desc: string }>;
  layers: Record<LayerKey, { name: string; sub: string }>;
}

export const AETHER_I18N: Record<AetherLang, AetherDictionary> = {
  tr: {
    backDashboard: "Panel",
    studioSubtitle: "AETHER STUDIO",
    liveFeed: "CANLI VERİ",
    demoFallback: "ÖNİZLEME VERİSİ",
    splitSingle: "Tek Grafik",
    splitMtf: "MTF Böl (5m/1h)",
    splitCross: "Çapraz (NDX/XAU)",
    alertMode: "Alarm Kur",
    alertModeHint: "Fiyat alarmı kurmak için grafikte herhangi bir seviyeye tıkla",
    exportPng: "PNG Paylaş",
    exportSuccess: "Analiz kartı PNG olarak indirildi.",
    simBreaking: "5dk Test",
    newsBtn: "Haberler",
    presetsTitle: "AKILLI GÖRÜNÜMLER",
    savedLayoutsTitle: "KAYITLI PROFİLLERİM",
    saveLayoutPlaceholder: "Profil adı...",
    saveBtn: "Kaydet",
    cleanAll: "Temizle",
    layersTitle: "GRAFİK KATMANLARI",
    adaptiveTitle: "ADAPTİF MOTOR",
    fakeoutRadar: "Kırılım Radarı:",
    activePattern: "Formasyon:",
    reset: "Sıfırla",
    candleMove: "Mum Hareketi",
    threshold5m: "5dk Eşik",
    aiScore: "Etki Skoru",
    askDeepSeek: "DeepSeek Otopsi",
    analyzingAi: "DeepSeek analiz ediyor...",
    confluenceLbl: "Kesişim:",
    matchedCandlesLbl: "Eşleşen Mum:",
    tmRangeLbl: "Zaman Makinesi 60dk (%90):",
    shortcutsHint: "Tekerlek: Yakınlaştır · Sürükle: Kaydır · 1-7: Grafik · F: Odak · R: Sıfırla",
    newsHeader: "CANLI HABER & MUM EŞLEŞME",
    scopeRelevant: "Bu Grafik",
    scopeAll: "Tüm Haberler",
    engineLabel: "5dk Etki Doğrulama Eşiği:",
    legPerm: "Kalıcı Makro",
    legConf: "5dk Doğrulandı",
    legPend: "5dk Test",
    focusCandle: "Muma Odaklan",
    switchSymbol: "Grafiğe Geç",
    filterAll: "Tümü",
    filterMatched: "Mum Eşleşen",
    filterPermanent: "Kalıcı Makro",
    filterConfirmed: "Doğrulanmış",
    statusPermanent: "KALICI",
    statusConfirmed: "DOĞRULANDI",
    statusPending: "5DK TEST",
    statusInfo: "PİYASA",
    alertModalTitle: "Fiyat Alarmı Oluştur (Telegram)",
    alertPriceLbl: "Hedef Seviye",
    alertConditionLbl: "Koşul",
    alertConditionAbove: "Fiyat Üstüne Çıkınca",
    alertConditionBelow: "Fiyat Altına İnince",
    zonesSuffix: "Bölge",
    alertNotePlaceholder: "Alarm notu (ör. SMC OB + Fib 0.618)",
    alertSubmit: "Alarmı Kaydet",
    alertCancel: "İptal",
    alertCreatedOk: "Fiyat alarmı başarıyla oluşturuldu.",
    alertAuthWarn: "Alarm kaydı için yönetici oturumu gerekiyor (yerel önizlemede kaydedildi).",
    profileSaved: "Çalışma profili kaydedildi.",
    profileLoaded: "Profil yüklendi.",
    simStarted: "5dk haber doğrulama testi başlatıldı.",
    noNewsFound: "Seçili filtrede eşleşen haber bulunamadı.",
    syncedCrosshair: "Senkron Crosshair Aktif",
    toggleLayers: "Katmanlar",
    focusMode: "Odak",
    exitFocusMode: "Odaktan Çık",
    themeMatteDark: "Space Black Mat",
    themeMatteLight: "Paper Mat Açık",
    searchInstruments: "Enstrüman ara (BTC, EUR, Gümüş, US500…)",
    allMarketsBtn: "Piyasalar",
    catAll: "Tümü",
    catFavorites: "Favoriler",
    catIndices: "Endeksler",
    catFx: "Döviz (FX)",
    catCrypto: "Kripto",
    catCommodities: "Emtia & Metal",
    pinFavorite: "Üst şeride sabitle",
    unpinFavorite: "Favorilerden çıkar",
    noInstrumentMatch: "Aramanızla eşleşen enstrüman bulunamadı.",
    presets: {
      smc: "SMC Pro",
      harmonic: "Harmonik Lab",
      macro: "Makro & Haber",
      full: "Tam Kesişim",
    },
    chartTypes: {
      candles: {
        short: "Mum",
        desc: "Klasik kurumsal OHLC mumları. SMC blokları, FVG boşlukları ve haber işaretçileri tam fitil ve gövde uçlarına kilitlenir.",
      },
      heikin: {
        short: "Heikin Ashi",
        desc: "Yumuşatılmış HA trend mumları. Harmonik XABCD ve Fibonacci ankrajları HA gövde geometrisine uyarlanır, trend akışı öne çıkar.",
      },
      hollow: {
        short: "İçi Boş",
        desc: "Yoğun katman analizleri için yüksek nefes alan içi boş mumlar. OB, FVG ve Harmonik poligonlar çakışmadan net okunur.",
      },
      area: {
        short: "Alan",
        desc: "İpek gradyan alan görünümü. SMC blokları şeffaf yatay şeritlere, haber eşleşmeleri ise doğrudan fiyat eğrisi düğümlerine dönüşür.",
      },
      line: {
        short: "Çizgi",
        desc: "Ultra temiz kurumsal kapanış çizgisi. Harmonik ağ, trend kanalı ve Fibonacci rayları yüksek kontrastla eğri üzerinde parlar.",
      },
      bars: {
        short: "OHLC Bar",
        desc: "Bloomberg tarzı keskin kurumsal çubuklar. Destek/Direnç, Market Profile (POC/VAH/VAL) ve BOS/CHoCH çizgileri için maksimum okunabilirlik.",
      },
      baseline: {
        short: "Referans",
        desc: "VWAP referans çizgisine göre üst/alt polarite ayırır; alıcı/satıcı katman kontrastını dinamik dengeler.",
      },
    },
    layers: {
      smc_ob: { name: "SMC Order Block & FVG", sub: "Kurumsal talep/arz + boşluk" },
      smc_struct: { name: "Yapı (BOS / CHoCH)", sub: "Kırılım & likidite taraması" },
      harmonic: { name: "Harmonik & Klasik Form.", sub: "XABCD + PRZ + Üçgen/Takoz" },
      sr_fakeout: { name: "Destek/Direnç & Fakeout", sub: "Fraktal S/R + Kırılım Radarı" },
      fibo: { name: "Fibonacci & Projeksiyon", sub: "0.382–0.786 + Altın Cep + Ext" },
      channel: { name: "Trend Kanalı", sub: "Lineer regresyon koridoru" },
      timemachine: { name: "Zaman Makinesi (%5–95)", sub: "Kalibre ufuk fiyat bandı" },
      profile_gex: { name: "Market Profile & GEX", sub: "POC / VAH / VAL + Opsiyon Duvarı" },
      confluence: { name: "Kesişim Isı Haritası", sub: "Çoklu katman çakışma bölgeleri" },
      signals_ema: { name: "Canlı Sinyal & EMA/VWAP", sub: "ATR Merdiven TP/SL + EMA 20/50" },
      news_pins: { name: "Haber-Mum Eşleşmeleri", sub: "5dk doğrulanmış mum pinleri" },
    },
  },
  en: {
    backDashboard: "Panel",
    studioSubtitle: "AETHER STUDIO",
    liveFeed: "LIVE FEED",
    demoFallback: "PREVIEW DATA",
    splitSingle: "Single",
    splitMtf: "Split MTF (5m/1h)",
    splitCross: "Cross (NDX/XAU)",
    alertMode: "Set Alert",
    alertModeHint: "Click any price level on the chart to set a Telegram price alert",
    exportPng: "Export PNG",
    exportSuccess: "Analysis card exported as PNG.",
    simBreaking: "5m Test",
    newsBtn: "News",
    presetsTitle: "SMART WORKSPACES",
    savedLayoutsTitle: "MY SAVED PROFILES",
    saveLayoutPlaceholder: "Profile name...",
    saveBtn: "Save",
    cleanAll: "Clear",
    layersTitle: "INTELLIGENCE LAYERS",
    adaptiveTitle: "ADAPTIVE ENGINE",
    fakeoutRadar: "Breakout Radar:",
    activePattern: "Pattern:",
    reset: "Reset",
    candleMove: "Candle Move",
    threshold5m: "5m Threshold",
    aiScore: "Impact Score",
    askDeepSeek: "DeepSeek Autopsy",
    analyzingAi: "DeepSeek analyzing...",
    confluenceLbl: "Confluence:",
    matchedCandlesLbl: "Matched Candles:",
    tmRangeLbl: "Time Machine 60m (90%):",
    shortcutsHint: "Wheel: Zoom · Drag: Pan · 1-7: Chart · F: Focus · R: Reset",
    newsHeader: "LIVE NEWS & CANDLE SYNC",
    scopeRelevant: "This Chart",
    scopeAll: "All News",
    engineLabel: "5m Verification Threshold:",
    legPerm: "Permanent Macro",
    legConf: "5m Confirmed",
    legPend: "5m Testing",
    focusCandle: "Focus Candle",
    switchSymbol: "Open Chart",
    filterAll: "All",
    filterMatched: "Candle Linked",
    filterPermanent: "Macro Perm.",
    filterConfirmed: "Confirmed",
    statusPermanent: "PERMANENT",
    statusConfirmed: "CONFIRMED",
    statusPending: "5M CHECK",
    statusInfo: "MARKET",
    alertModalTitle: "Create Price Alert (Telegram)",
    alertPriceLbl: "Target Level",
    alertConditionLbl: "Condition",
    alertConditionAbove: "Price Crosses Above",
    alertConditionBelow: "Price Crosses Below",
    zonesSuffix: "Zones",
    alertNotePlaceholder: "Alert note (e.g. SMC OB + Fib 0.618)",
    alertSubmit: "Save Alert",
    alertCancel: "Cancel",
    alertCreatedOk: "Price alert created successfully.",
    alertAuthWarn: "Admin session required for Telegram alert (saved locally for preview).",
    profileSaved: "Workspace profile saved.",
    profileLoaded: "Profile loaded.",
    simStarted: "5m news verification test started.",
    noNewsFound: "No news items match the current filter.",
    syncedCrosshair: "Synced Crosshair Active",
    toggleLayers: "Layers",
    focusMode: "Focus",
    exitFocusMode: "Exit Focus",
    themeMatteDark: "Space Black Matte",
    themeMatteLight: "Paper Matte Light",
    searchInstruments: "Search instrument (BTC, EUR, Silver, US500…)",
    allMarketsBtn: "Markets",
    catAll: "All",
    catFavorites: "Favorites",
    catIndices: "Indices",
    catFx: "Forex (FX)",
    catCrypto: "Crypto",
    catCommodities: "Metals & Energy",
    pinFavorite: "Pin to top bar",
    unpinFavorite: "Remove from favorites",
    noInstrumentMatch: "No instruments match your search.",
    presets: {
      smc: "SMC Pro",
      harmonic: "Harmonic Lab",
      macro: "Macro & News",
      full: "Full Confluence",
    },
    chartTypes: {
      candles: {
        short: "Candles",
        desc: "Institutional OHLC candlesticks. SMC blocks, FVG imbalances, and news beacons lock precisely to wick and body extremes.",
      },
      heikin: {
        short: "Heikin Ashi",
        desc: "Smoothed HA trend candles. Harmonic XABCD and Fibonacci anchors adapt to HA body geometry to highlight clean trend flow.",
      },
      hollow: {
        short: "Hollow",
        desc: "High-breathability hollow candlesticks designed for dense multi-layer stacks (OB + FVG + Harmonic polygons) with zero clutter.",
      },
      area: {
        short: "Area",
        desc: "Silk gradient mountain curve. SMC blocks transform into translucent horizontal ribbons and news pins snap directly onto curve nodes.",
      },
      line: {
        short: "Line",
        desc: "Razor-sharp institutional close line. Harmonic webs, regression channels, and Fibonacci rails radiate cleanly across vertices.",
      },
      bars: {
        short: "OHLC Bars",
        desc: "Classic Bloomberg-grade tick bars delivering maximum legibility for S/R zones, Market Profile (POC/VAH/VAL), and BOS/CHoCH lines.",
      },
      baseline: {
        short: "Baseline",
        desc: "Splits price polarity above/below dynamic VWAP reference, auto-balancing bullish/bearish overlay contrast.",
      },
    },
    layers: {
      smc_ob: { name: "SMC Order Block & FVG", sub: "Institutional demand/supply + gaps" },
      smc_struct: { name: "Structure (BOS / CHoCH)", sub: "Structure breaks & liquidity sweeps" },
      harmonic: { name: "Harmonic & Classic Pat.", sub: "XABCD + PRZ + Wedge/Triangle" },
      sr_fakeout: { name: "S/R Zones & Fakeout", sub: "Fractal S/R + Breakout Radar" },
      fibo: { name: "Fibonacci & Projections", sub: "0.382–0.786 + Golden Pocket + Ext" },
      channel: { name: "Trend Channel", sub: "Linear regression corridor" },
      timemachine: { name: "Time Machine (5–95%)", sub: "Calibrated forward range cone" },
      profile_gex: { name: "Market Profile & GEX", sub: "POC / VAH / VAL + Option Walls" },
      confluence: { name: "Confluence Heatmap", sub: "Multi-layer overlap zones" },
      signals_ema: { name: "Live Signal & EMA/VWAP", sub: "ATR Ladder TP/SL + EMA 20/50" },
      news_pins: { name: "News-Candle Links", sub: "5m verified impact beacons" },
    },
  },
};
