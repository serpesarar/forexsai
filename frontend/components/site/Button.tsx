import Link from "next/link";
import { Loader2 } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";

type Variant = "primary" | "secondary" | "ghost";
type Size = "md" | "lg";

const BASE =
  "inline-flex select-none items-center justify-center gap-2 whitespace-nowrap rounded-full font-semibold transition-[background-color,border-color,color,transform] duration-150 ease-out active:scale-[0.98] motion-reduce:active:scale-100 disabled:pointer-events-none disabled:opacity-50";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-brand text-canvas hover:bg-brand/90",
  secondary: "bg-raised text-ink hover:bg-overlay",
  ghost: "text-ink-2 hover:bg-line/[0.06] hover:text-ink",
};

const SIZES: Record<Size, string> = { md: "h-11 px-5 text-[15px]", lg: "h-[52px] px-7 text-[17px]" };

const classes = (variant: Variant, size: Size, extra: string) => `${BASE} ${VARIANTS[variant]} ${SIZES[size]} ${extra}`;

interface Shared {
  variant?: Variant;
  size?: Size;
  className?: string;
  children: ReactNode;
}

export function ButtonLink({ href, variant = "primary", size = "md", className = "", children }: Shared & { href: string }) {
  const cls = classes(variant, size, className);
  if (href.startsWith("mailto:")) return <a href={href} className={cls}>{children}</a>;
  return <Link href={href} className={cls}>{children}</Link>;
}

export function Button({
  variant = "primary", size = "md", className = "", loading = false, disabled, children, type = "button", ...rest
}: Shared & { loading?: boolean } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type={type} disabled={disabled || loading} aria-busy={loading} className={classes(variant, size, className)} {...rest}>
      {loading && <Loader2 size={16} className="animate-spin" aria-hidden />}
      {children}
    </button>
  );
}
