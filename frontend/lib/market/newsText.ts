/**
 * Haber servisinin Türkçe yazdığı kısa metinlerin İngilizce karşılıkları. Servis yalnız Türkçe üretir;
 * Türkçe arayüzde kendi metni aynen kalır, İngilizcede kod ve ölçümlerden yeniden kurulur.
 */
import type { NewsEvent, NewsReaction, ReactionVerdict } from "@/lib/api/newsReactions";
import { formatNumber } from "@/lib/market/format";

const KIND_EN: Record<string, string> = {
  fomc: "Fed decision", ecb: "ECB decision", nfp: "US jobs report", cpi: "US CPI", pce: "US PCE", fed_chair: "Fed chair", gdp: "US growth",
  ppi: "US PPI", retail: "Retail sales", claims: "Jobless claims", adp: "ADP jobs", ism: "ISM", jolts: "JOLTS", umich: "Michigan sentiment",
  us_pmi: "US PMI", eia_crude: "EIA oil stocks", opec: "OPEC", tariff: "Tariffs/trade", geopolitics: "Geopolitics", cb_decision: "Rate decision",
  cb_speak: "Central bank", macro_print: "Economic data", tariff_trade: "Tariffs/trade", energy: "Energy", metals: "Metals",
  politics_us: "US politics", big_tech: "Big tech", germany_eu: "Germany/EU", market_move: "Market", other: "Other",
};
export const kindText = (e: Pick<NewsEvent, "kind" | "kind_label">, tr: boolean) => (tr ? e.kind_label : KIND_EN[e.kind] ?? e.kind_label);

const NOTE_EN: Record<ReactionVerdict, string> = {
  strong: "(stronger than expected)", elevated: "(bigger than usual)", reversed: "(strong move, later reversed)",
  priced_in: "(may have been priced in)", weak: "(weaker than expected)", usual: "(usual reaction)",
  unlinked: "(strong move; this story may not be the cause)",
};
export const noteText = (r: NewsReaction, tr: boolean) => (tr || !r.verdict ? r.note : NOTE_EN[r.verdict]);

const EXTRA_EN: Partial<Record<ReactionVerdict, string>> = {
  reversed: " By the 60th minute the price had crossed to the other side.",
  weak: " There was no clear move beforehand.",
  unlinked: " Stories of this size rarely move the price, so look for another cause.",
};

export function explanationText(r: NewsReaction, tr: boolean): string | undefined {
  const main = r.windows?.["15"];
  if (tr || !r.explanation || !r.verdict || !main) return tr ? r.explanation : undefined;
  const bigger = Math.max(1, Math.round((1 - main.pct) * 100));
  const pre = r.verdict === "priced_in" && r.pre ? ` The hour before had already moved ${formatNumber(r.pre.ratio, 1)} times the usual.` : "";
  return `Bigger moves happen ${bigger}% of the time at this hour.${EXTRA_EN[r.verdict] ?? pre}`;
}

export function surpriseText(s: string | null, tr: boolean): string | null {
  if (tr || !s) return s;
  if (s.includes("üstünde")) return "The figure came in above the forecast.";
  if (s.includes("altında")) return "The figure came in below the forecast.";
  return "The figure matched the forecast; no surprise.";
}

const SOURCE_EN: [string, string][] = [
  ["Beyaz Saray başkanlık kararları", "White House executive actions"], ["Beyaz Saray haberler", "White House news"], ["(doğrudan)", "(direct)"],
  ["(üçüncü taraf)", "(third party)"], ["(eski ForexLive)", "(formerly ForexLive)"], ["para politikası", "monetary policy"], ["konuşmalar", "speeches"],
  ["makro gösterge", "economic indicators"], ["makro sorgu", "macro search"], ["genel haber", "general news"], [" basın", " press"],
  [" haberler", " news"], [" borsa", " stocks"], [" emtia", " commodities"], [" ekonomi", " economy"],
];
export const sourceText = (s: string, tr: boolean) => (tr ? s : SOURCE_EN.reduce((out, [a, b]) => out.replace(a, b), s));

/** Kaynağın neden sustuğu: teknik hata kodu ziyaretçiye gösterilmez. */
export function quietReason(reason: string, tr: boolean): string {
  const days = /^(\d+) gündür/.exec(reason)?.[1];
  if (days) return tr ? reason : `nothing new for ${days} ${days === "1" ? "day" : "days"}`;
  if (reason.startsWith("hiç yanıt yok")) return tr ? "yanıt alamıyoruz" : "not responding";
  return tr ? "kapalı" : "switched off";
}

/** Kaynak kodu ("google_news_macro") → okunur ad; bilinmeyen kodda alt çizgiler boşluğa döner. */
const SOURCE_NAME: Record<string, string> = {
  financialjuice_rss: "FinancialJuice RSS",
  financialjuice_tg: "FinancialJuice Telegram",
  marketfeed_tg: "Market Feed Telegram",
  insiderpaper_tg: "Insider Paper Telegram",
  walterbloomberg_tg: "Walter Bloomberg Telegram",
  seekingalpha_currents: "Seeking Alpha Market Currents",
  investinglive: "investingLive (eski ForexLive)",
  truth_trump: "Trump — Truth Social (doğrudan)",
  trumpstruth_rss: "trumpstruth.org RSS (üçüncü taraf)",
  fed_press: "Federal Reserve basın",
  fed_monetary: "Federal Reserve para politikası",
  fed_speeches: "Federal Reserve konuşmalar",
  ecb_press: "ECB basın",
  boe_news: "Bank of England",
  boj_news: "Bank of Japan",
  whitehouse_news: "Beyaz Saray haberler",
  whitehouse_actions: "Beyaz Saray başkanlık kararları",
  eia_press: "EIA basın",
  cnbc_top: "CNBC Top News",
  cnbc_markets: "CNBC Markets",
  cnbc_world: "CNBC World",
  bloomberg_markets: "Bloomberg Markets",
  investing_news: "Investing.com haberler",
  investing_stocks: "Investing.com borsa",
  investing_macro: "Investing.com makro gösterge",
  investing_commod: "Investing.com emtia",
  fxstreet: "FXStreet",
  marketwatch_top: "MarketWatch",
  nasdaq_markets: "Nasdaq.com",
  oilprice: "OilPrice.com",
  mining_com: "Mining.com",
  thehill_economy: "The Hill ekonomi",
  disclosetv_tg: "Disclose.tv Telegram",
  aljazeera: "Al Jazeera",
  guardian_world: "Guardian World",
  bbc_world: "BBC World",
  fox_latest: "Fox News",
  google_news_macro: "Google News makro sorgu",
  finnhub_general: "Finnhub genel haber",
  alpaca_news: "Alpaca News WebSocket",
  benzinga_ws: "Benzinga News Stream",
};
export const sourceName = (id: string, tr: boolean) => sourceText(SOURCE_NAME[id] ?? id.replace(/_/g, " "), tr);
