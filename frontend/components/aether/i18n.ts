import type { ChartType, LayerKey } from "./types";

export type AetherLang = "tr" | "en";

export interface AetherDictionary {
  backDashboard: string;
  liveFeed: string;
  demoFallback: string;
  splitSingle: string;
  splitMtf: string;
  splitCross: string;
  alertMode: string;
  alertModeHint: string;
  exportSuccess: string;
  simBreaking: string;
  newsBtn: string;
  presetsTitle: string;
  savedLayoutsTitle: string;
  saveLayoutPlaceholder: string;
  saveBtn: string;
  cleanAll: string;
  reset: string;
  candleMove: string;
  threshold5m: string;
  aiScore: string;
  askDeepSeek: string;
  analyzingAi: string;
  confluenceLbl: string;
  matchedCandlesLbl: string;
  scopeAll: string;
  engineLabel: string;
  focusCandle: string;
  switchSymbol: string;
  filterAll: string;
  statusPermanent: string;
  statusConfirmed: string;
  statusPending: string;
  statusInfo: string;
  alertModalTitle: string;
  alertPriceLbl: string;
  alertConditionLbl: string;
  alertConditionAbove: string;
  alertConditionBelow: string;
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
  channelFitBtn: string;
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
  shareChart: string;
  shareSuccess: string;
  wakeLockOn: string;
  wakeLockOff: string;
  landscapeMode: string;
  exitLandscape: string;
  chartStyleLabel: string;
  closeSheet: string;
  channelSettingsTitle: string;
  fullscreenBtn: string;
  exitFullscreenBtn: string;
  groupLevels: string;
  groupTrend: string;
  groupEvents: string;
  noDataHere: string;
  soloOn: string;
  soloOff: string;
  deleteBtn: string;
  presets: Record<"calm" | "smc" | "harmonic" | "macro" | "full", string>;
  chartTypes: Record<ChartType, { short: string; desc: string }>;
  layers: Record<LayerKey, { name: string; short: string; sub: string }>;
}

export const AETHER_I18N: Record<AetherLang, AetherDictionary> = {
  tr: {
    backDashboard: "Panel",
    liveFeed: "Canlı",
    demoFallback: "Örnek veri",
    splitSingle: "Tek grafik",
    splitMtf: "İki zaman dilimi (5m/1h)",
    splitCross: "İki piyasa (NDX/XAU)",
    alertMode: "Alarm kur",
    alertModeHint: "Haber almak istediğin fiyata grafikte dokun",
    exportSuccess: "Grafik resmi indirildi.",
    simBreaking: "5dk Test",
    newsBtn: "Haberler",
    presetsTitle: "Hazır görünümler",
    savedLayoutsTitle: "Kaydettiğim görünümler",
    saveLayoutPlaceholder: "Bu görünüme bir ad ver",
    saveBtn: "Kaydet",
    cleanAll: "Hepsini kapat",
    reset: "Görünümü sıfırla",
    candleMove: "Fiyat ne yaptı",
    threshold5m: "Eşik",
    aiScore: "Etki puanı",
    askDeepSeek: "Bu hareketi açıkla",
    analyzingAi: "Açıklama hazırlanıyor",
    confluenceLbl: "Kesişim:",
    matchedCandlesLbl: "Eşleşen Mum:",
    scopeAll: "Tüm Haberler",
    engineLabel: "Bir haber şu kadar oynatırsa işaretlenir",
    focusCandle: "Grafikte göster",
    switchSymbol: "Grafiğini aç",
    filterAll: "Tümü",
    statusPermanent: "Kalıcı etki",
    statusConfirmed: "Fiyatı oynattı",
    statusPending: "İzleniyor",
    statusInfo: "Piyasa haberi",
    alertModalTitle: "Fiyat alarmı",
    alertPriceLbl: "Fiyat",
    alertConditionLbl: "Ne zaman haber verelim?",
    alertConditionAbove: "Üstüne çıkınca",
    alertConditionBelow: "Altına inince",
    alertNotePlaceholder: "Kendine bir not (isteğe bağlı)",
    alertSubmit: "Alarmı kur",
    alertCancel: "Vazgeç",
    alertCreatedOk: "Alarm kuruldu. Fiyat oraya gelince Telegram'dan yazacağız.",
    alertAuthWarn: "Alarm kurulamadı. Bağlantını ve oturumunu kontrol edip yeniden dene.",
    profileSaved: "Görünüm kaydedildi",
    profileLoaded: "Görünüm açıldı",
    simStarted: "5dk haber doğrulama testi başlatıldı.",
    noNewsFound: "Bu seçimle eşleşen haber yok.",
    syncedCrosshair: "Senkron Crosshair Aktif",
    channelSpanLbl: "Kanal uzunluğu",
    channelAuto: "Otomatik",
    channelManual: "Manuel",
    channelExtendLbl: "İleriye uzat",
    channelFitBtn: "Ekrana sığdır",
    toggleLayers: "Göstergeler",
    focusMode: "Odak",
    exitFocusMode: "Odaktan Çık",
    themeMatteDark: "Koyu grafik",
    themeMatteLight: "Açık renkli grafik",
    searchInstruments: "Altın, euro, bitcoin…",
    allMarketsBtn: "Tüm piyasalar",
    catAll: "Tümü",
    catFavorites: "Takip listem",
    catIndices: "Borsalar",
    catFx: "Döviz",
    catCrypto: "Kripto",
    catCommodities: "Altın ve petrol",
    pinFavorite: "Takip listeme ekle",
    unpinFavorite: "Takip listemden çıkar",
    noInstrumentMatch: "Bu adla bir piyasa bulamadık.",
    touchCrosshairHint: "İncelemek için basılı tut, yakınlaştırmak için iki parmak kullan",
    shareChart: "Grafiği paylaş",
    shareSuccess: "Grafik paylaşıma hazır.",
    wakeLockOn: "Ekran açık kalıyor",
    wakeLockOff: "Ekranı açık tut",
    landscapeMode: "Yan çevir",
    exitLandscape: "Dik çevir",
    chartStyleLabel: "Grafik tipi",
    closeSheet: "Kapat",
    channelSettingsTitle: "Trend kanalı ayarları",
    fullscreenBtn: "Tam ekran",
    exitFullscreenBtn: "Tam ekrandan çık",
    groupLevels: "Fiyat nerede dönebilir?",
    groupTrend: "Yön ne tarafa?",
    groupEvents: "Haberler ve şekiller",
    noDataHere: "Bu aralıkta gösterecek bir şey yok",
    soloOn: "Yalnız bunu göster",
    soloOff: "Tümünü geri getir",
    deleteBtn: "Sil",
    presets: {
      calm: "Sade",
      smc: "Alıcı ve satıcı bölgeleri",
      harmonic: "Formasyonlar",
      macro: "Haber odaklı",
      full: "Hepsi",
    },
    chartTypes: {
      candles: {
        short: "Mum",
        desc: "Her çubuk o sürede fiyatın açılışını, kapanışını ve uçlarını gösterir",
      },
      heikin: {
        short: "Heikin Ashi",
        desc: "Mumları yumuşatır, trendi izlemek kolaylaşır",
      },
      hollow: {
        short: "İçi boş",
        desc: "Yükselen mumların içi boş çizilir",
      },
      area: {
        short: "Alan",
        desc: "Kapanış fiyatlarını dolgulu bir alan olarak çizer",
      },
      line: {
        short: "Çizgi",
        desc: "Yalnız kapanış fiyatlarını çizgiyle birleştirir",
      },
      bars: {
        short: "Çubuk",
        desc: "Açılış ve kapanışı küçük çentiklerle gösterir",
      },
      baseline: {
        short: "Referans",
        desc: "Fiyatın ortalamanın üstünde mi altında mı olduğunu ayırır",
      },
    },
    layers: {
      smc_ob: { name: "Büyük alıcı ve satıcı bölgeleri", short: "Bölgeler", sub: "Order block ve FVG boşlukları" },
      smc_struct: { name: "Yön kırılımları", short: "Kırılım", sub: "Önceki tepe ya da dibin aşıldığı yerler (BOS, CHoCH)" },
      harmonic: { name: "Formasyonlar", short: "Formasyon", sub: "Harmonik desenler, üçgen ve takoz" },
      sr_fakeout: { name: "Destek ve direnç", short: "Destek/direnç", sub: "Fiyatın sık sık döndüğü seviyeler" },
      hist_sr: { name: "Eski büyük seviyeler", short: "Eski seviyeler", sub: "Haftalar öncesinden kalan, yeniden denenmemiş fiyatlar" },
      fibo: { name: "Fibonacci", short: "Fibonacci", sub: "Son hareketin geri çekilme oranları" },
      channel: { name: "Trend kanalı", short: "Kanal", sub: "Fiyatın içinde ilerlediği eğimli koridor" },
      timemachine: { name: "Olası gidişat", short: "Gidişat", sub: "Geçmiş hareketlere göre fiyatın kalabileceği aralık" },
      profile_gex: { name: "En çok işlem gören fiyatlar", short: "Hacim", sub: "Market profile (POC, VAH, VAL) ve opsiyon duvarları" },
      confluence: { name: "Kesişen bölgeler", short: "Kesişim", sub: "Birden çok göstergenin aynı yeri işaret ettiği alanlar" },
      signals_ema: { name: "Ortalama çizgileri", short: "Ortalamalar", sub: "EMA 20 ve 50, VWAP, ATR seviyeleri" },
      news_pins: { name: "Haber işaretleri", short: "Haberler", sub: "Fiyatı oynatan haberler, mumun üstünde" },
    },
  },
  en: {
    backDashboard: "Panel",
    liveFeed: "Live",
    demoFallback: "Sample data",
    splitSingle: "Single chart",
    splitMtf: "Two timeframes (5m/1h)",
    splitCross: "Two markets (NDX/XAU)",
    alertMode: "Set alert",
    alertModeHint: "Tap the price you want to hear about",
    exportSuccess: "Chart image downloaded.",
    simBreaking: "5m Test",
    newsBtn: "News",
    presetsTitle: "Ready-made views",
    savedLayoutsTitle: "My saved views",
    saveLayoutPlaceholder: "Name this view",
    saveBtn: "Save",
    cleanAll: "Turn all off",
    reset: "Reset view",
    candleMove: "What price did",
    threshold5m: "Threshold",
    aiScore: "Impact score",
    askDeepSeek: "Explain this move",
    analyzingAi: "Writing the explanation",
    confluenceLbl: "Confluence:",
    matchedCandlesLbl: "Matched Candles:",
    scopeAll: "All News",
    engineLabel: "A story is marked when it moves price by",
    focusCandle: "Show on chart",
    switchSymbol: "Open its chart",
    filterAll: "All",
    statusPermanent: "Lasting effect",
    statusConfirmed: "Moved the price",
    statusPending: "Watching",
    statusInfo: "Market news",
    alertModalTitle: "Price alert",
    alertPriceLbl: "Price",
    alertConditionLbl: "When should we tell you?",
    alertConditionAbove: "When it goes above",
    alertConditionBelow: "When it goes below",
    alertNotePlaceholder: "A note to yourself (optional)",
    alertSubmit: "Set alert",
    alertCancel: "Cancel",
    alertCreatedOk: "Alert set. We'll message you on Telegram when price gets there.",
    alertAuthWarn: "The alert wasn't set. Check your connection and sign-in, then try again.",
    profileSaved: "View saved",
    profileLoaded: "View opened",
    simStarted: "5m news verification test started.",
    noNewsFound: "No stories match this selection.",
    syncedCrosshair: "Synced Crosshair Active",
    channelSpanLbl: "Channel length",
    channelAuto: "Automatic",
    channelManual: "Manual",
    channelExtendLbl: "Extend forward",
    channelFitBtn: "Fit to screen",
    toggleLayers: "Indicators",
    focusMode: "Focus",
    exitFocusMode: "Exit Focus",
    themeMatteDark: "Dark chart",
    themeMatteLight: "Light chart",
    searchInstruments: "Gold, euro, bitcoin…",
    allMarketsBtn: "All markets",
    catAll: "All",
    catFavorites: "My watchlist",
    catIndices: "Indices",
    catFx: "Currencies",
    catCrypto: "Crypto",
    catCommodities: "Gold and oil",
    pinFavorite: "Add to my watchlist",
    unpinFavorite: "Remove from my watchlist",
    noInstrumentMatch: "We couldn't find a market with that name.",
    touchCrosshairHint: "Hold to inspect, pinch to zoom",
    shareChart: "Share chart",
    shareSuccess: "Chart ready to share.",
    wakeLockOn: "Screen stays on",
    wakeLockOff: "Keep screen on",
    landscapeMode: "Turn sideways",
    exitLandscape: "Turn upright",
    chartStyleLabel: "Chart type",
    closeSheet: "Close",
    channelSettingsTitle: "Trend channel settings",
    fullscreenBtn: "Full screen",
    exitFullscreenBtn: "Exit full screen",
    groupLevels: "Where might price turn?",
    groupTrend: "Which way is it heading?",
    groupEvents: "News and shapes",
    noDataHere: "Nothing to show in this range",
    soloOn: "Show only",
    soloOff: "Restore all",
    deleteBtn: "Delete",
    presets: {
      calm: "Simple",
      smc: "Buyer and seller zones",
      harmonic: "Patterns",
      macro: "News first",
      full: "Everything",
    },
    chartTypes: {
      candles: {
        short: "Candles",
        desc: "Each candle shows open, close and extremes for that period",
      },
      heikin: {
        short: "Heikin Ashi",
        desc: "Smooths the candles so the trend is easier to follow",
      },
      hollow: {
        short: "Hollow",
        desc: "Rising candles are drawn hollow",
      },
      area: {
        short: "Area",
        desc: "Closing prices as a filled area",
      },
      line: {
        short: "Line",
        desc: "Closing prices joined by a line",
      },
      bars: {
        short: "Bars",
        desc: "Small ticks mark open and close",
      },
      baseline: {
        short: "Baseline",
        desc: "Separates price above and below the average",
      },
    },
    layers: {
      smc_ob: { name: "Large buyer and seller zones", short: "Zones", sub: "Order blocks and FVG gaps" },
      smc_struct: { name: "Direction breaks", short: "Breaks", sub: "Where a previous high or low was passed (BOS, CHoCH)" },
      harmonic: { name: "Patterns", short: "Patterns", sub: "Harmonic shapes, triangles and wedges" },
      sr_fakeout: { name: "Support and resistance", short: "Support/resistance", sub: "Levels where price often turns" },
      hist_sr: { name: "Older major levels", short: "Older levels", sub: "Prices from weeks ago that haven't been retested" },
      fibo: { name: "Fibonacci", short: "Fibonacci", sub: "Pullback ratios of the last move" },
      channel: { name: "Trend channel", short: "Channel", sub: "The sloped corridor price is moving in" },
      timemachine: { name: "Possible range", short: "Range", sub: "Where price may stay, judging by past moves" },
      profile_gex: { name: "Most traded prices", short: "Volume", sub: "Market profile (POC, VAH, VAL) and option walls" },
      confluence: { name: "Overlapping zones", short: "Overlap", sub: "Areas several indicators agree on" },
      signals_ema: { name: "Average lines", short: "Averages", sub: "EMA 20 and 50, VWAP, ATR levels" },
      news_pins: { name: "News markers", short: "News", sub: "Stories that moved price, pinned to the candle" },
    },
  },
};
