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
  channelSpanLbl: string;
  channelAuto: string;
  channelManual: string;
  channelExtendLbl: string;
  channelDragHint: string;
  channelPositionLbl: string;
  channelFitBtn: string;
  channelContainLbl: string;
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
  touchCrosshairHint: string;
  touchInspectActive: string;
  shareChart: string;
  shareSuccess: string;
  wakeLockOn: string;
  wakeLockOff: string;
  landscapeMode: string;
  exitLandscape: string;
  chartStyleLabel: string;
  closeSheet: string;
  workspacesBtn: string;
  channelSettingsTitle: string;
  fullscreenBtn: string;
  exitFullscreenBtn: string;
  tierCritical: string;
  tierHigh: string;
  tierContext: string;
  presetBadges: {
    smc: string;
    harmonic: string;
    macro: string;
    full: string;
  };
  presets: {
    smc: string;
    harmonic: string;
    macro: string;
    full: string;
  };
  chartTypes: Record<ChartType, { short: string; desc: string }>;
  layers: Record<LayerKey, { name: string; short: string; sub: string }>;
}

export const AETHER_I18N: Record<AetherLang, AetherDictionary> = {
  tr: {
    backDashboard: "Panel",
    studioSubtitle: "AETHER STUDIO",
    liveFeed: "PİYASA",
    demoFallback: "DEMO",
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
    engineLabel: "5 dk etki eşiği",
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
    alertAuthWarn: "Alarm kaydedilemedi. Oturumunu ve bağlantını kontrol et.",
    profileSaved: "Çalışma profili kaydedildi.",
    profileLoaded: "Profil yüklendi.",
    simStarted: "5dk haber doğrulama testi başlatıldı.",
    noNewsFound: "Seçili filtrede eşleşen haber bulunamadı.",
    syncedCrosshair: "Senkron Crosshair Aktif",
    channelSpanLbl: "Kanal Uzunluğu",
    channelAuto: "Oto",
    channelManual: "Manuel",
    channelExtendLbl: "İleri Uzantı",
    channelDragHint: "Kanal ucunu sürükleyerek uzat",
    channelPositionLbl: "Kanal Konumu",
    channelFitBtn: "Kanalı Sığdır",
    channelContainLbl: "Uyum",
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
    touchCrosshairHint: "Basılı tut: İncele · 2 parmak: Zoom",
    touchInspectActive: "İNCELEME MODU",
    shareChart: "Grafiği Paylaş",
    shareSuccess: "Analiz kartı paylaşıma hazır.",
    wakeLockOn: "Ekran Açık Kalıyor",
    wakeLockOff: "Ekranı Açık Tut",
    landscapeMode: "Yatay Sinema",
    exitLandscape: "Dikey Mod",
    chartStyleLabel: "GRAFİK TİPİ",
    closeSheet: "Kapat",
    workspacesBtn: "Modlar",
    channelSettingsTitle: "Trend Kanalı Ayarları",
    fullscreenBtn: "Tam Ekran",
    exitFullscreenBtn: "Tam Ekrandan Çık",
    tierCritical: "Kritik",
    tierHigh: "Önemli",
    tierContext: "Bağlam",
    presetBadges: {
      smc: "KRİTİK",
      harmonic: "FORMASYON",
      macro: "MAKRO",
      full: "TAM GÜÇ",
    },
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
      smc_ob: { name: "Order Block & FVG", short: "OB · FVG", sub: "Kurumsal talep/arz + boşluk" },
      smc_struct: { name: "Yapı (BOS / CHoCH)", short: "BOS", sub: "Kırılım & likidite taraması" },
      harmonic: { name: "Formasyonlar", short: "Formasyon", sub: "XABCD + PRZ + Üçgen/Takoz" },
      sr_fakeout: { name: "S/R & Fakeout", short: "S/R", sub: "Aktif 240B fraktal S/R + Kırılım Radarı" },
      hist_sr: { name: "Makro Tarihi S/R", short: "Makro S/R", sub: "Son 240 bar dışı bakir tarihi seviyeler" },
      fibo: { name: "Fibonacci", short: "Fibonacci", sub: "0.382–0.786 + Altın Cep + Ext" },
      channel: { name: "Trend Kanalı", short: "Trend", sub: "Lineer regresyon koridoru" },
      timemachine: { name: "Zaman Makinesi", short: "Zaman M.", sub: "Kalibre ufuk fiyat bandı" },
      profile_gex: { name: "Market Profile & GEX", short: "Profil", sub: "POC / VAH / VAL + Opsiyon Duvarı" },
      confluence: { name: "Kesişim Isı Haritası", short: "Kesişim", sub: "Çoklu katman çakışma bölgeleri" },
      signals_ema: { name: "EMA / VWAP + ATR", short: "EMA · VWAP", sub: "Örnek ATR seviyeleri + EMA 20/50" },
      news_pins: { name: "Haber İşaretleri", short: "Haber Pini", sub: "5dk doğrulanmış mum pinleri" },
    },
  },
  en: {
    backDashboard: "Panel",
    studioSubtitle: "AETHER STUDIO",
    liveFeed: "MARKET",
    demoFallback: "DEMO",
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
    engineLabel: "5m threshold",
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
    alertAuthWarn: "Alert was not saved. Check your connection and session.",
    profileSaved: "Workspace profile saved.",
    profileLoaded: "Profile loaded.",
    simStarted: "5m news verification test started.",
    noNewsFound: "No news items match the current filter.",
    syncedCrosshair: "Synced Crosshair Active",
    channelSpanLbl: "Channel Span",
    channelAuto: "Auto",
    channelManual: "Manual",
    channelExtendLbl: "Forward Ray",
    channelDragHint: "Drag handle to resize channel",
    channelPositionLbl: "Channel Pos",
    channelFitBtn: "Fit Channel",
    channelContainLbl: "Fit",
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
    touchCrosshairHint: "Hold: Inspect · Pinch: Zoom",
    touchInspectActive: "INSPECT MODE",
    shareChart: "Share Chart",
    shareSuccess: "Analysis card ready to share.",
    wakeLockOn: "Screen Awake On",
    wakeLockOff: "Keep Screen Awake",
    landscapeMode: "Landscape Cinema",
    exitLandscape: "Portrait Mode",
    chartStyleLabel: "CHART STYLE",
    closeSheet: "Close",
    workspacesBtn: "Modes",
    channelSettingsTitle: "Trend Channel Settings",
    fullscreenBtn: "Full Screen",
    exitFullscreenBtn: "Exit Full Screen",
    tierCritical: "Critical",
    tierHigh: "High",
    tierContext: "Context",
    presetBadges: {
      smc: "CORE",
      harmonic: "PATTERN",
      macro: "MACRO",
      full: "FULL",
    },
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
      smc_ob: { name: "Order Block & FVG", short: "OB · FVG", sub: "Institutional demand/supply + gaps" },
      smc_struct: { name: "BOS / CHoCH", short: "BOS", sub: "Structure breaks & liquidity sweeps" },
      harmonic: { name: "Patterns", short: "Patterns", sub: "XABCD + PRZ + Wedge/Triangle" },
      sr_fakeout: { name: "S/R Zones & Fakeout", short: "S/R", sub: "Active 240B fractal S/R + Breakout Radar" },
      hist_sr: { name: "Historical Macro S/R", short: "Macro S/R", sub: "Untested macro levels outside last 240 bars" },
      fibo: { name: "Fibonacci", short: "Fibo", sub: "0.382–0.786 + Golden Pocket + Ext" },
      channel: { name: "Trend Channel", short: "Trend", sub: "Linear regression corridor" },
      timemachine: { name: "Time Machine", short: "Time M.", sub: "Calibrated forward range cone" },
      profile_gex: { name: "Market Profile & GEX", short: "Profile", sub: "POC / VAH / VAL + Option Walls" },
      confluence: { name: "Confluence Heatmap", short: "Confluence", sub: "Multi-layer overlap zones" },
      signals_ema: { name: "EMA / VWAP + ATR", short: "EMA · VWAP", sub: "ATR reference levels + EMA 20/50" },
      news_pins: { name: "News-Candle Links", short: "News Pins", sub: "5m verified impact beacons" },
    },
  },
};
