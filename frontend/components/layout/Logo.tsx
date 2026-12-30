import Link from "next/link";
import { Mascot } from "@/components/feedback/Mascot";

/** Fitil, sitenin yüzü. */
export function Logo({ href = "/", compact = false }: { href?: string; compact?: boolean }) {
  return (
    <Link href={href} aria-label="ForexsAI" className="flex h-11 shrink-0 items-center gap-2 rounded-xl">
      <Mascot size={34} />
      <span className={`font-display text-xl font-bold leading-none text-ink ${compact ? "max-sm:sr-only" : ""}`}>
        Forexs<span className="text-brand">AI</span>
      </span>
    </Link>
  );
}
