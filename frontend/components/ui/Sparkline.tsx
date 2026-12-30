/** Son iki günün saatlik kapanışları. Süs değil özet: yön zaten yanında yazıyla verilir. */
export function Sparkline({ values, up, className = "" }: { values: number[]; up: boolean; className?: string }) {
  if (values.length < 2) return null;
  const min = Math.min(...values);
  const span = Math.max(...values) - min || 1;
  const points = values.map((v, i) => `${((i / (values.length - 1)) * 100).toFixed(1)},${(26 - ((v - min) / span) * 24).toFixed(1)}`).join(" ");
  return (
    <svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden className={className}>
      <polyline points={points} fill="none" stroke={up ? "rgb(var(--fx-up))" : "rgb(var(--fx-down))"} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}
