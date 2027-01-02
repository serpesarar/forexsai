import Link from "next/link";

/** Logo: boynuzu yükselen bir mum olan gergedan (tools/logo). Ad "Forex + SAI" diye okunur; renk ayrımı bunu gösterir. */
export function Logo({ href = "/", compact = false }: { href?: string; compact?: boolean }) {
  return (
    <Link href={href} aria-label="ForexSAI" className="flex h-11 shrink-0 items-center gap-2 rounded-xl">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/logo/mark.svg" alt="" width={35} height={38} className="h-[38px] w-[35px]" />
      <span className={`font-display text-xl font-bold leading-none text-ink ${compact ? "max-sm:sr-only" : ""}`}>
        Forex<span className="text-brand">SAI</span>
      </span>
    </Link>
  );
}
