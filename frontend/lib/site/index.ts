"use client";

import { useI18n } from "@/lib/i18n";
import { en } from "./en";
import { tr, type SiteCopy } from "./tr";

const COPY = { tr, en };

export const CONTACT = {
  support: "support@forexsai.com",
  privacy: "privacy@forexsai.com",
  careers: "careers@forexsai.com",
} as const;

export function useSiteCopy(): SiteCopy {
  return COPY[useI18n().locale];
}

export type AuthErrorCode = keyof SiteCopy["auth"]["errors"];

/** Sunucunun hata kodunu kullanıcının dilindeki metne çevirir; bilinmeyen kod genel mesaja düşer. */
export function authErrorText(copy: SiteCopy, code: string | null | undefined): string {
  const errors: Record<string, string> = copy.auth.errors;
  return (code && errors[code]) || copy.auth.errors.UNKNOWN;
}

export type { SiteCopy };
