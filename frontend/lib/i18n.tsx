"use client";

import { createContext, useContext, useState, useEffect, ReactNode } from "react";
import { getStoredLocale, useI18nStore } from "./i18n/store";

const translations = {
  en: () => import("@/messages/en.json").then((m) => m.default),
  tr: () => import("@/messages/tr.json").then((m) => m.default),
};

type Locale = "en" | "tr";

interface I18nContextType {
  locale: Locale;
  messages: any;
  setLocale: (locale: Locale) => void;
  t: (key: string) => any;
}

const I18nContext = createContext<I18nContextType | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  // Single source of truth: ride Zustand useI18nStore so NeuralNav, AetherChartStudio,
  // MobileBottomNav, and all legacy panels remain 100% synchronized on load and toggle.
  const locale = useI18nStore((s) => s.locale);
  const setStoreLocale = useI18nStore((s) => s.setLocale);
  const [messages, setMessages] = useState<any>({});

  useEffect(() => {
    const preferred = getStoredLocale();
    if (preferred !== useI18nStore.getState().locale) useI18nStore.setState({ locale: preferred });
    // Doğru dil çizildikten sonra app/layout.tsx'teki ilk boyama gizlemesini kaldır.
    requestAnimationFrame(() => delete document.documentElement.dataset.localePending);
  }, []);

  useEffect(() => {
    let active = true;
    translations[locale]().then((msgs) => {
      if (active) setMessages(msgs);
    });
    document.documentElement.lang = locale;
    return () => {
      active = false;
    };
  }, [locale]);

  const setLocale = (newLocale: Locale) => {
    setStoreLocale(newLocale);
  };

  const t = (key: string): any => {
    const keys = key.split(".");
    let value = messages;
    for (const k of keys) {
      value = value?.[k];
    }
    // Return arrays and objects as-is, strings as-is, fallback to key
    if (value === undefined || value === null) return key;
    return value;
  };

  return (
    <I18nContext.Provider value={{ locale, messages, setLocale, t }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n() {
  const context = useContext(I18nContext);
  if (!context) throw new Error("useI18n must be used within I18nProvider");
  return context;
}
