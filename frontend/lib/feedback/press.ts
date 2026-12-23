/** Dokunuşun hareket kanalı: bırakınca hafif esneme ve yaylı oturma (squash and stretch). */

const RELEASE_MS = 260;
/** Geniş kartlarda aynı oran gözü yorar; yalnız düğme boyutundakiler esner. */
const MAX_WIDTH_PX = 320;
const RELEASE_FRAMES: Keyframe[] = [
  { scale: "0.972 0.955", easing: "cubic-bezier(0.22, 1, 0.36, 1)" },
  { scale: "1.014 1.022", offset: 0.45, easing: "cubic-bezier(0.4, 0, 0.2, 1)" },
  { scale: "0.997 0.994", offset: 0.75, easing: "cubic-bezier(0.4, 0, 0.2, 1)" },
  { scale: "1 1" },
];

export function isMotionReduced(): boolean {
  return document.documentElement.dataset.motion === "reduced" || matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export function playPressRelease(el: Element): void {
  if (!el.matches('button, [role="button"]') || el.matches('[role="switch"]') || typeof el.animate !== "function") return;
  if (isMotionReduced() || el.getBoundingClientRect().width > MAX_WIDTH_PX) return;
  el.animate(RELEASE_FRAMES, { duration: RELEASE_MS });
}
