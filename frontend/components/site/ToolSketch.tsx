/** Araç anlatımlarının yanındaki küçük şemalar; süs değil, aracın ne gösterdiğini çizer. */
const LINE = "fill-none stroke-ink-2";
const PATH = "M4 62 L26 48 L44 56 L66 34 L88 44 L110 26";

const SKETCHES = [
  <g key="chart">
    <path d="M0 20H220M0 74H220" strokeDasharray="4 5" className="stroke-line/25" />
    <path d="M4 62 L28 46 L48 58 L74 32 L98 50 L124 26 L150 44 L178 24 L216 36" strokeWidth={2} className={LINE} />
    {[74, 124, 178].map((cx, i) => <circle key={cx} cx={cx} cy={[32, 26, 24][i]} r={3.5} className="fill-down" />)}
    {[48, 98, 150].map((cx, i) => <circle key={cx} cx={cx} cy={[58, 50, 44][i]} r={3.5} className="fill-up" />)}
  </g>,
  <g key="band">
    <path d="M110 26 L216 6 V66 Z" className="fill-brand/20 stroke-brand/50" />
    <path d={PATH} strokeWidth={2} className={LINE} />
    <path d="M110 78H216" className="stroke-down" strokeDasharray="4 4" />
    <circle cx={110} cy={26} r={3.5} className="fill-brand" />
  </g>,
  <g key="breakout">
    <path d="M0 34H220" className="stroke-ink-3" strokeDasharray="4 5" />
    <path d="M4 66 L30 40 L52 60 L82 38 L104 56 L130 16" strokeWidth={2} className={LINE} />
    <path d="M130 16 L160 24 L216 6" strokeWidth={2} className="fill-none stroke-up" />
    <path d="M130 16 L158 46 L216 72" strokeWidth={2} strokeDasharray="5 5" className="fill-none stroke-down" />
  </g>,
  <g key="news">
    {[0, 1, 2, 3].map((i) => (
      <g key={i} transform={`translate(0 ${8 + i * 20})`}>
        <rect width={34} height={8} rx={4} className={i === 0 ? "fill-brand" : "fill-raised"} />
        <rect x={44} width={[150, 120, 164, 92][i]} height={8} rx={4} className={i === 0 ? "fill-ink-2" : "fill-line/[0.12]"} />
      </g>
    ))}
  </g>,
];

export function ToolSketch({ index }: { index: number }) {
  return <svg viewBox="0 0 220 88" className="h-24 w-full max-w-[240px]" aria-hidden>{SKETCHES[index]}</svg>;
}
