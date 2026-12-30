import type { ReactNode } from "react";
import { SiteFooter } from "@/components/site/SiteFooter";
import { SiteHeader } from "@/components/site/SiteHeader";

export default function PublicLayout({ children }: { children: ReactNode }) {
  return (
    <div className="site-root flex min-h-[100dvh] flex-col bg-canvas text-ink">
      <SiteHeader />
      <main id="icerik" className="flex-1 p-0">{children}</main>
      <SiteFooter />
    </div>
  );
}
