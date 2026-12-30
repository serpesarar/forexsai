"use client";

import Link from "next/link";
import { Mascot } from "@/components/feedback/Mascot";
import { useI18n } from "@/lib/i18n";

export default function NotFound() {
  const tr = useI18n().locale === "tr";
  return (
    <main className="flex min-h-[80vh] flex-col items-center justify-center bg-canvas px-5 text-center text-ink">
      <Mascot size={140} mood="worried" label={tr ? "Sai'ye dokun" : "Tap Sai"} />
      <h1 className="mt-8 font-display !text-[32px] !font-bold">{tr ? "Sai bu sayfayı bulamadı" : "Sai couldn't find this page"}</h1>
      <p className="mt-3 max-w-md text-[17px] leading-7 text-ink-2">
        {tr ? "Uzağı iyi göremez ama burada gerçekten bir şey yok. Adres değişmiş olabilir." : "It can't see far, but there really is nothing here. The address may have changed."}
      </p>
      <Link href="/" className="mt-7 inline-flex min-h-[52px] items-center rounded-full bg-brand px-7 text-[17px] font-semibold text-canvas">{tr ? "Ana sayfaya dön" : "Go to the home page"}</Link>
    </main>
  );
}
