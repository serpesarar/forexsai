/**
 * Sai'nin iskeleti, tek kaynak: üç boyutlu modelden çıkan parçalar, eklem yerleri ve yüz ölçüleri.
 * Arayüzdeki maskot (DOM) ve ana sayfanın sahnesi (canvas) aynı parçaları kullanır.
 */
import { SAI_SPRITES } from "./saiSprites";

export type SaiPart = keyof typeof SAI_SPRITES;
export const saiImage = (part: SaiPart) => `/maskot/${part}.webp`;

/** Parçaların döndüğü noktalar (çizim birimi) */
export const JOINT: Record<Exclude<SaiPart, "body" | "head" | "horn"> | "neck", readonly [number, number]> = {
  tail: [10.5, 48], farBack: [25, 58], farFront: [45, 58], nearBack: [13.3, 57], nearFront: [34.3, 57], neck: [34, 50], ear: [33.5, 31],
};
export const SAI_EYE = { x: 49.6, y: 41, rx: 3.5, ry: 4.6 } as const;
export const SAI_MOUTH = { rest: "M57 57.6 Q64 61.2 71 57.4", smile: "M55.5 56.6 Q64 65 72 56" } as const;
export const SAI_INK = "#0b1020";

export const FEET_Y = 76;
const HORN_TIP = [77.2, 13.3] as const;
const RAD = Math.PI / 180;

/** Boynuz ucunun ayaklara ve gövde ortasına göre yeri (çizim birimi). head: derece, eksi = kafa yukarı. */
export function hornTip(head: number): { dx: number; up: number } {
  const [nx, ny] = JOINT.neck;
  const x = HORN_TIP[0] - nx;
  const y = HORN_TIP[1] - ny;
  const cos = Math.cos(head * RAD);
  const sin = Math.sin(head * RAD);
  return { dx: nx + x * cos - y * sin - 44, up: FEET_Y - (ny + x * sin + y * cos) };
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

/** Sahnede çizim birimi başına en çok bu kadar piksel gerekir; resimler bir kez bu boya indirilir, her karede küçültülmez */
const SCENE_PPU = 4;
let images: Record<SaiPart, HTMLCanvasElement> | null = null;
let loading: Promise<void> | null = null;

/** Çizim gerçekten yapıldı mı: küçültülmüş kopyada görünür piksel arar */
function isBlank(sheet: HTMLCanvasElement): boolean {
  const probe = document.createElement("canvas");
  probe.width = probe.height = 12;
  const pen = probe.getContext("2d", { willReadFrequently: true });
  if (!pen) return false;
  pen.drawImage(sheet, 0, 0, 12, 12);
  const { data } = pen.getImageData(0, 0, 12, 12);
  for (let i = 3; i < data.length; i += 4) if (data[i] > 8) return false;
  return true;
}

/**
 * iPhone'da (WebKit) decode() bitmiş bir resmin ilk çizimi ara sıra boş çıkıyor ve Sai başsız kalıyordu.
 * Parça bu yüzden dolu olduğu görülene kadar yeniden çizilir; olmazsa hata verir ve Sai hiç çizilmez.
 */
async function sheetOf(part: SaiPart): Promise<HTMLCanvasElement> {
  const [, , w, h] = SAI_SPRITES[part].box;
  for (let attempt = 0; attempt < 12; attempt++) {
    const image = new Image();
    image.src = saiImage(part);
    await image.decode();
    const sheet = document.createElement("canvas");
    sheet.width = w * SCENE_PPU;
    sheet.height = h * SCENE_PPU;
    const pen = sheet.getContext("2d");
    if (!pen) break;
    pen.imageSmoothingQuality = "high";
    pen.drawImage(image, 0, 0, sheet.width, sheet.height);
    if (!isBlank(sheet)) return sheet;
    await new Promise((resolve) => setTimeout(resolve, 50 * (attempt + 1)));
  }
  throw new Error(`Sai: ${part} çizilemedi`);
}

/** Sahnenin parçalarını bir kez indirir. Hepsi hazır olana kadar paintSai bir şey çizmez. */
export function loadSai(): Promise<void> {
  loading ??= (async () => {
    const parts = Object.keys(SAI_SPRITES) as SaiPart[];
    const loaded = await Promise.all(parts.map(async (part) => [part, await sheetOf(part)] as const));
    images = Object.fromEntries(loaded) as Record<SaiPart, HTMLCanvasElement>;
  })().catch(() => { loading = null; });
  return loading;
}

/** Ayakların ortası (0, 0) olacak şekilde çizer; ölçek ve konum çağıranın dönüşümündedir. */
export function paintSai(ctx: CanvasRenderingContext2D, pose: SaiPose) {
  if (!images) return;
  const art = images;
  const put = (part: SaiPart) => {
    const [x, y, w, h] = SAI_SPRITES[part].box;
    ctx.drawImage(art[part], x, y, w, h);
  };
  const turn = (deg: number, [x, y]: readonly [number, number]) => {
    ctx.translate(x, y);
    ctx.rotate(deg * RAD);
    ctx.translate(-x, -y);
  };
  /** Yürüyüş: çapraz ayaklar birlikte. Ayak öne giderken yerden kalkar, geri giderken basar. */
  const leg = (part: "farBack" | "farFront" | "nearBack" | "nearFront", offset: number) => {
    const phase = pose.step + offset;
    ctx.save();
    ctx.translate(0, -Math.max(0, Math.cos(phase)) * pose.stride * 0.13);
    turn(-Math.sin(phase) * pose.stride, JOINT[part]);
    put(part);
    ctx.restore();
  };

  ctx.save();
  ctx.scale(pose.squashX, pose.squashY);
  ctx.translate(-44, -FEET_Y);
  leg("farBack", Math.PI);
  leg("farFront", 0);
  // Adım atarken gövde iner kalkar ve hafifçe yalpalar
  ctx.translate(0, -Math.abs(Math.sin(pose.step)) * pose.stride * 0.07);
  turn(Math.sin(pose.step * 2) * pose.stride * 0.035, [28, 60]);
  ctx.save();
  turn(pose.tail, JOINT.tail);
  put("tail");
  ctx.restore();
  put("body");
  leg("nearBack", 0);
  leg("nearFront", Math.PI);

  turn(pose.head, JOINT.neck);
  if (pose.glow > 0.02) {
    const halo = ctx.createRadialGradient(73, 28, 0, 73, 28, 36);
    halo.addColorStop(0, `rgba(103, 232, 249, ${pose.glow * 0.6})`);
    halo.addColorStop(1, "rgba(103, 232, 249, 0)");
    ctx.fillStyle = halo;
    ctx.fillRect(37, -8, 72, 72);
  }
  put("head");
  ctx.save();
  turn(pose.ear, JOINT.ear);
  put("ear");
  ctx.restore();
  put("horn");

  const { x, y, rx, ry } = SAI_EYE;
  const open = Math.max(0.1, pose.eye);
  ctx.fillStyle = SAI_INK;
  ctx.beginPath();
  ctx.ellipse(x, y, rx, ry * open, 0, 0, Math.PI * 2);
  ctx.fill();
  if (pose.eye > 0.5) {
    const iris = ctx.createRadialGradient(x, y + 2.4, 0, x, y + 2.4, 3.2);
    iris.addColorStop(0, "rgba(34, 211, 238, 0.75)");
    iris.addColorStop(1, "rgba(34, 211, 238, 0)");
    ctx.fillStyle = iris;
    ctx.fill();
    ctx.fillStyle = "#fff";
    ctx.beginPath();
    ctx.ellipse(x + 1.1, y - 1.9, 1.15, 1.4, 0, 0, Math.PI * 2);
    ctx.ellipse(x - 1.2, y + 1.9, 0.5, 0.5, 0, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.strokeStyle = SAI_INK;
  ctx.globalAlpha *= 0.82;
  ctx.lineCap = "round";
  ctx.lineWidth = 1.8;
  ctx.stroke(new Path2D(pose.smile ? SAI_MOUTH.smile : SAI_MOUTH.rest));
  ctx.restore();
}
