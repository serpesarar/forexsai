import { useI18nStore } from "@/lib/i18n/store";

/** Fiyatı seçili dilin alışkanlığıyla yazar: 27.780,00 · 27,780.00 */
export function formatNumber(value: number, maxDecimals = 2, minDecimals = maxDecimals): string {
  const locale = useI18nStore.getState().locale === "tr" ? "tr-TR" : "en-US";
  return value.toLocaleString(locale, { minimumFractionDigits: minDecimals, maximumFractionDigits: maxDecimals });
}

/** Büyük fiyatlarda tek, küçüklerde iki ondalık. */
export const formatQuote = (p: number) => (p >= 1000 ? formatNumber(p, 1, 0) : formatNumber(p, 2));

/** Tam sayı yüzde: %62 · 62% */
export const wholePercent = (v: number) => {
  const n = Math.round(v);
  return useI18nStore.getState().locale === "tr" ? `%${n}` : `${n}%`;
};
