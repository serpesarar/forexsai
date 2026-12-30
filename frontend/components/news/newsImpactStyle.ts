/** Önem ve tepki renkleri. Yeşil/kırmızı bilinçli kullanılmaz: renk yön söylemez. */
import type { NewsImportance, ReactionVerdict } from "@/lib/api/newsReactions";

type Bi = readonly [tr: string, en: string];

export const IMPORTANCE: Record<NewsImportance, { label: Bi; hint: Bi; badge: string }> = {
  critical: { label: ["Çok önemli", "Very important"], hint: ["Birinci sınıf veri ya da karar, açıklandığı anda", "A top-tier release or decision, as it lands"], badge: "bg-brand text-canvas" },
  high: { label: ["Önemli", "Important"], hint: ["İkinci sınıf veri, resmi ya da çok kaynaklı son dakika", "Second-tier data, official or multi-source breaking news"], badge: "bg-warn/20 text-warn" },
  medium: { label: ["Orta", "Medium"], hint: ["İlk elden piyasa haberi", "First-hand market news"], badge: "bg-info/15 text-info" },
  low: { label: ["Düşük", "Minor"], hint: ["Özet, görüş ya da ikinci el haber", "Summary, opinion or second-hand news"], badge: "bg-raised text-ink-2" },
};

export const VERDICT_COLOR: Record<ReactionVerdict, string> = {
  strong: "#FBBF24", elevated: "#FBBF24", reversed: "#D9B8F5", priced_in: "#A9C1FF", weak: "#A9C1FF", unlinked: "#A5949F", usual: "#B8C2D4",
};
export const PENDING_COLOR = "#A5949F";
