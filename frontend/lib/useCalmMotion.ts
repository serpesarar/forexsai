"use client";

import { useReducedMotionConfig } from "framer-motion";
import { useEffect, useState } from "react";

/** Hareket azaltılsın mı? İlk çizimde sunucuyla aynı cevabı (hayır) verir, yoksa sayfa bağlanırken uyumsuzluk hatası çıkar. */
export function useCalmMotion(): boolean {
  const reduced = useReducedMotionConfig() ?? false;
  const [ready, setReady] = useState(false);
  useEffect(() => setReady(true), []);
  return ready && reduced;
}
