/** Sai'nin çizimi, tek kaynak. Arayüzdeki maskot (SVG) ve ana sayfanın sahnesi (canvas) aynı yolları kullanır. */

export const SAI = {
  tail: "M7 51 Q2 53 4 60",
  body: "M6 54 C6 41 16 35 30 36 L48 40 L50 60 C48 67 40 69 30 69 L17 69 C10 69 6 63 6 54Z",
  ear: "M31 29 Q24 14 31 11 Q40 13 41 27Z",
  earInner: "M33 23 Q29.5 16 32 14.5 Q36.5 17 37 23Z",
  crest: "M54 27 Q55 19 60 15 Q64 22 63 33Z",
  head: "M26 40 C26 27 36 20 47 21 C57 22 62 29 66 36 C74 38 79 44 78 52 C77 60 70 64 60 63 C54 66 46 67 39 63 C30 59 26 50 26 40Z",
  /** Hikâyenin başındaki boynuz ve kırıldıktan sonrası */
  plainHorn: "M65 41 Q69 22 83 11 Q83 30 77 43Z",
  brokenHorn: "M65 41 L68.5 30 L72 33.5 L77 27.5 L78 43Z",
} as const;

/** Uzak bacaklar koyu, yakın bacaklar açık: [x, y, genişlik, yükseklik, yarıçap] */
export const SAI_LEGS = {
  far: [[15, 58, 11, 17, 5], [36, 58, 11, 17, 5]],
  near: [[9, 60, 12, 16, 5.5], [30, 60, 12, 16, 5.5]],
} as const;

export const SAI_COLOR = { skin: "#cdd6ea", far: "#7e8aa8", light: "#f4f7ff", shade: "#b4bfd8", ear: "#dfe5f4", earInner: "#8b97b5", crest: "#22b8d3" } as const;

export const FEET_Y = 76;
const NECK = [36, 50] as const;
const HORN = { pivot: [71, 40], tilt: 16, tip: 8 } as const;
const RAD = Math.PI / 180;

/** Boynuz ucunun ayaklara ve gövde ortasına göre yeri (çizim birimi). head: derece, eksi = kafa yukarı. */
export function hornTip(head: number): { dx: number; up: number } {
  const reach = HORN.pivot[1] - HORN.tip;
  const x = HORN.pivot[0] + reach * Math.sin(HORN.tilt * RAD) - NECK[0];
  const y = HORN.pivot[1] - reach * Math.cos(HORN.tilt * RAD) - NECK[1];
  const cos = Math.cos(head * RAD);
  const sin = Math.sin(head * RAD);
  return { dx: NECK[0] + x * cos - y * sin - 44, up: FEET_Y - (NECK[1] + x * sin + y * cos) };
}

export interface SaiPose {
  /** Derece */
  head: number;
  ear: number;
  tail: number;
  /** Adım evresi (radyan) ve genliği (derece) */
  step: number;
  stride: number;
  squashX: number;
  squashY: number;
  /** 0 kapalı, 1 açık */
  eye: number;
  /** 0 ile 1 arası boynuz ışıltısı */
  glow: number;
  smile: boolean;
}

let paths: Record<keyof typeof SAI, Path2D> | null = null;

/** Ayakların ortası (0, 0) olacak şekilde çizer; ölçek ve konum çağıranın dönüşümündedir. */
export function paintSai(ctx: CanvasRenderingContext2D, pose: SaiPose) {
  paths ??= Object.fromEntries(Object.entries(SAI).map(([k, d]) => [k, new Path2D(d)])) as Record<keyof typeof SAI, Path2D>;
  const fill = (path: Path2D, color: string | CanvasGradient) => {
    ctx.fillStyle = color;
    ctx.fill(path);
  };
  const turn = (deg: number, x: number, y: number) => {
    ctx.translate(x, y);
    ctx.rotate(deg * RAD);
    ctx.translate(-x, -y);
  };
  const legs = (set: readonly (readonly [number, number, number, number, number])[], color: string, offset: number) => {
    set.forEach(([x, y, w, h, r], i) => {
      ctx.save();
      turn(Math.sin(pose.step + offset + i * Math.PI) * pose.stride, x + w / 2, y);
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.roundRect(x, y, w, h, r);
      ctx.fill();
      ctx.restore();
    });
  };

  ctx.save();
  ctx.scale(pose.squashX, pose.squashY);
  ctx.translate(-44, -FEET_Y);
  ctx.lineCap = "round";

  ctx.save();
  turn(pose.tail, 7, 51);
  ctx.strokeStyle = SAI_COLOR.shade;
  ctx.lineWidth = 3;
  ctx.stroke(paths.tail);
  ctx.restore();

  legs(SAI_LEGS.far, SAI_COLOR.far, Math.PI / 2);
  // Adım atarken gövde hafifçe iner kalkar
  ctx.translate(0, -Math.abs(Math.sin(pose.step)) * pose.stride * 0.07);
  fill(paths.body, SAI_COLOR.skin);
  legs(SAI_LEGS.near, SAI_COLOR.skin, 0);

  turn(pose.head, NECK[0], NECK[1]);
  ctx.save();
  turn(pose.ear, 36, 28);
  fill(paths.ear, SAI_COLOR.ear);
  fill(paths.earInner, SAI_COLOR.earInner);
  ctx.restore();
  fill(paths.crest, SAI_COLOR.crest);
  const skin = ctx.createLinearGradient(0, 21, 0, 65);
  skin.addColorStop(0.45, SAI_COLOR.light);
  skin.addColorStop(1, SAI_COLOR.shade);
  fill(paths.head, skin);

  ctx.save();
  turn(HORN.tilt, HORN.pivot[0], HORN.pivot[1]);
  if (pose.glow > 0.02) {
    const halo = ctx.createRadialGradient(71, 22, 0, 71, 22, 34);
    halo.addColorStop(0, `rgba(103, 232, 249, ${pose.glow * 0.6})`);
    halo.addColorStop(1, "rgba(103, 232, 249, 0)");
    ctx.fillStyle = halo;
    ctx.fillRect(37, -12, 68, 68);
  }
  ctx.strokeStyle = "#22d3ee";
  ctx.lineWidth = 2.6;
  ctx.beginPath();
  ctx.moveTo(71, HORN.tip);
  ctx.lineTo(71, 40);
  ctx.stroke();
  const horn = ctx.createLinearGradient(0, 16, 0, 41);
  horn.addColorStop(0, "#67e8f9");
  horn.addColorStop(1, "#0fb5d3");
  ctx.fillStyle = horn;
  ctx.beginPath();
  ctx.roundRect(65.5, 16, 11, 25, 3.5);
  ctx.fill();
  ctx.restore();

  ctx.fillStyle = "#04060c";
  ctx.beginPath();
  ctx.ellipse(52, 40, 3.2, 4.3 * Math.max(0.12, pose.eye), 0, 0, Math.PI * 2);
  ctx.fill();
  if (pose.eye > 0.5) {
    ctx.fillStyle = "#fff";
    ctx.beginPath();
    ctx.arc(53.2, 38.4, 1, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.fillStyle = SAI_COLOR.far;
  ctx.beginPath();
  ctx.ellipse(73, 48, 1.3, 1.8, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = "#04060c";
  ctx.lineWidth = 2.2;
  ctx.beginPath();
  ctx.moveTo(pose.smile ? 55.5 : 57, pose.smile ? 53 : 54);
  ctx.quadraticCurveTo(63, pose.smile ? 62 : 58, pose.smile ? 70 : 69, pose.smile ? 53.5 : 54.5);
  ctx.stroke();
  ctx.restore();
}
