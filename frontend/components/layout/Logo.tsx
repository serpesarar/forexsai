import Link from "next/link";
import { Mascot } from "@/components/feedback/Mascot";

/** Sai, sitenin yüzü. Ad "Forex + SAI" diye okunur; renk ayrımı bunu gösterir. */
export function Logo({ href = "/", compact = false }: { href?: string; compact?: boolean }) {
  return (
    <Link href={href} aria-label="ForexSAI" className="flex h-11 shrink-0 items-center gap-2 rounded-xl">
      <Mascot size={38} />
      <span className={`font-display text-xl font-bold leading-none text-ink ${compact ? "max-sm:sr-only" : ""}`}>
        Forex<span className="text-brand">SAI</span>
      </span>
    </Link>
  );
}
