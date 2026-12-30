"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { ChevronLeft } from "lucide-react";
import { Mascot } from "@/components/feedback/Mascot";
import { LanguageSwitcher } from "@/components/LanguageSwitcher";
import { useSiteCopy } from "@/lib/site";
import { ModelChorus } from "./ModelChorus";
import { useDocumentTitle } from "./SitePage";

interface AuthShellProps {
  title: string;
  lead?: ReactNode;
  children: ReactNode;
}

export function AuthShell({ title, lead, children }: AuthShellProps) {
  const { auth } = useSiteCopy();
  useDocumentTitle(title);
  return (
    <div className="grid min-h-[calc(100dvh-env(safe-area-inset-top)-env(safe-area-inset-bottom))] grid-cols-[minmax(0,1fr)] bg-canvas text-ink lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <main className="flex flex-col px-5 pb-10 sm:px-10">
        <div className="flex h-16 items-center justify-between">
          <Link href="/welcome" className="-ml-2 inline-flex h-11 items-center gap-1 rounded-full px-3 text-[15px] text-ink-2 transition-colors hover:text-ink">
            <ChevronLeft size={17} aria-hidden />
            {auth.back}
          </Link>
          <LanguageSwitcher />
        </div>
        <div className="mx-auto flex w-full max-w-[400px] flex-1 flex-col justify-center py-8">
          <Mascot size={88} label={auth.mascot} className="mb-5 -ml-2 self-start" />
          <h1 className="font-display !text-[38px] !font-bold !leading-tight">{title}</h1>
          {lead && <div className="mt-2.5 text-[15px] leading-6 text-ink-2">{lead}</div>}
          <div className="mt-8">{children}</div>
        </div>
      </main>
      <aside className="hidden flex-col justify-center bg-well px-12 py-16 lg:flex xl:px-20">
        <div className="mx-auto w-full max-w-xl">
          <p className="text-balance font-display text-[34px] font-bold leading-tight">{auth.asideTitle}</p>
          <p className="mb-9 mt-3 text-[15px] leading-7 text-ink-2">{auth.asideText}</p>
          <ModelChorus />
        </div>
      </aside>
    </div>
  );
}
