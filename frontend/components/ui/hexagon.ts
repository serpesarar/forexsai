/** Altı model, altı kenar: ana sayfadaki motor ve grafik ekranındaki oy altıgeni aynı geometriyi kullanır. */
export function hexCorner([cx, cy]: readonly number[], r: number, k: number): string {
  const a = (k / 6) * Math.PI * 2 - Math.PI / 2;
  return `${(cx + Math.cos(a) * r).toFixed(1)} ${(cy + Math.sin(a) * r).toFixed(1)}`;
}

export const hexagon = (center: readonly number[], r: number): string => `M${[0, 1, 2, 3, 4, 5].map((k) => hexCorner(center, r, k)).join("L")}Z`;

/** Merkezden dışa, k. kenarı kaplayan dilim. */
export const hexSlice = (center: readonly number[], r: number, k: number): string =>
  `M${center[0]} ${center[1]}L${hexCorner(center, r, k)}L${hexCorner(center, r, k + 1)}Z`;
