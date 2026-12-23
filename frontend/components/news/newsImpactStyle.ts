/** Önem ve tepki renkleri. Yeşil/kırmızı bilinçli kullanılmaz: renk yön söylemez. */
import type { NewsImportance, ReactionVerdict } from "@/lib/api/newsReactions";

export const IMPORTANCE: Record<NewsImportance, { label: string; hint: string; badge: string }> = {
  critical: { label: "Kritik", hint: "Birinci sınıf veri ya da karar, açıklandığı anda", badge: "bg-fuchsia-500/20 text-fuchsia-300 border-fuchsia-500/40" },
  high: { label: "Yüksek", hint: "İkinci sınıf veri, resmi ya da çok kaynaklı son dakika", badge: "bg-amber-500/20 text-amber-300 border-amber-500/40" },
  medium: { label: "Orta", hint: "İlk elden piyasa haberi", badge: "bg-sky-500/15 text-sky-300 border-sky-500/30" },
  low: { label: "Düşük", hint: "Özet, görüş ya da ikinci el haber", badge: "bg-slate-800 text-slate-500 border-slate-700" },
};

export const VERDICT_COLOR: Record<ReactionVerdict, string> = {
  strong: "#f59e0b", elevated: "#fbbf24", reversed: "#c084fc", priced_in: "#38bdf8", weak: "#7dd3fc", unlinked: "#64748b", usual: "#94a3b8",
};
export const PENDING_COLOR = "#475569";
