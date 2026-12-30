/**
 * Ana sayfa sahnesindeki Sai. Örnek fiyat düşünce iki sonuçtan biri olur: destek tutar, Sai mumu boynuzuyla
 * kaldırır; ya da destek kırılır, Sai altında durmaz, kenara çekilir. İkincisi bilerek vardır: her düşüşü
 * kurtaran bir maskot yanlış söz verirdi. Yalnız örnek piyasada oynar, gerçek fiyatta asla.
 */
import type { SaiPose } from "@/components/feedback/saiShape";

export type SaiPhase = "walk" | "notice" | "crouch" | "leap" | "push" | "fall" | "land" | "cheer" | "yield";

/** Süresi belli evreler (saniye) */
const SECONDS: Partial<Record<SaiPhase, number>> = { notice: 0.34, crouch: 0.2, leap: 0.3, push: 0.62, land: 0.2, cheer: 1.1, yield: 1.9 };
const NEXT: Partial<Record<SaiPhase, SaiPhase>> = { notice: "crouch", crouch: "leap", leap: "push", push: "fall", land: "cheer", cheer: "walk", yield: "walk" };
/** Kaç düşüşte bir destek kırılır */
const BREAK_EVERY = 3;
/** Düşüş, görünen fiyat aralığının bu kadarıysa harekete geçer; sert düşüşte dinlenmeyi beklemez */
const DROP = 0.075;
const BIG_DROP = 0.15;
const REST = 5;
const GRAVITY = 62;
const STEPS_PER_SECOND = 3.7;
export const PUSH_HEAD = -20;

const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const smooth = (t: number) => t * t * (3 - 2 * t);

export class SaiActor {
  phase: SaiPhase = "walk";
  /** Ayakların yerden yüksekliği (sahne birimi) */
  y = 0;
  /** Bu düşüşte destek tutacak mı? Fark ettiği anda belli olur. */
  breaks = false;
  private drops = 0;
  /** Destek kırılan mum bitti sayılır: aynı mumun altına bir daha girmez */
  private spent = false;
  private t = 0;
  private from = 0;
  private speed = 0;
  private rest = 2.5;
  private clock = 0;
  private shown: SaiPose | null = null;
  private step = 0;

  /** İtiş bitene kadar mum kapanmaz, zemin akmaz */
  get holding() {
    return this.phase === "notice" || this.phase === "crouch" || this.phase === "leap" || this.phase === "push" || this.phase === "yield";
  }
  /** Dinlendi, yürüyor ve kaldıracak mum bekliyor */
  get waiting() {
    return this.phase === "walk" && this.rest <= 0 && !this.spent;
  }
  /** Ziyaretçi fiyatı düşürdü: dinleniyorsa da kalkar */
  wake() {
    this.rest = 0;
  }
  get progress() {
    return Math.min(1, this.t / (SECONDS[this.phase] ?? 1));
  }

  /**
   * drop: canlı mumun açılışından düşüşü (aralığa oranla). gap: boynuz ucunun mumun altına değmesi için
   * ayakların çıkması gereken yükseklik. thin: fiyat çok yükseldi, altında destek yok. Evre değiştiyse yeni evreyi döner.
   */
  update(dt: number, drop: number, gap: number, thin = false): SaiPhase | null {
    this.clock += dt;
    this.follow(dt);
    this.t += dt;
    const reach = Math.max(0, gap);
    const to = (phase: SaiPhase) => {
      this.phase = phase;
      this.t = 0;
      this.from = this.y;
      this.speed = phase === "fall" ? 5 : 0;
      return phase;
    };

    if (this.phase === "walk") {
      this.step += dt * STEPS_PER_SECOND;
      this.rest -= dt;
      if (drop < DROP / 2) this.spent = false;
      if (this.spent) return null;
      return drop > BIG_DROP || (drop > DROP && this.rest <= 0) ? this.see(to, thin) : null;
    }
    if (this.phase === "leap") this.y = mix(this.from, reach, 1 - Math.pow(1 - this.progress, 2.2));
    // Mumu iterken temas kopmaz; mum yeşile dönüp fırlayınca Sai geride kalır
    if (this.phase === "push") this.y = Math.max(this.y, reach);
    if (this.phase === "fall") {
      this.speed -= GRAVITY * dt;
      this.y += this.speed * dt;
      if (this.y > 0) return null;
      this.y = 0;
      return to("land");
    }
    if (this.t < (SECONDS[this.phase] ?? 0)) return null;
    if (this.phase === "cheer" || this.phase === "yield") this.rest = REST;
    if (this.phase === "yield") this.spent = true;
    if (this.phase === "notice" && this.breaks) return to("yield");
    return to(NEXT[this.phase] ?? "walk");
  }

  private see(to: (phase: SaiPhase) => SaiPhase, thin: boolean) {
    this.drops += 1;
    this.breaks = thin || this.drops % BREAK_EVERY === 0;
    return to("notice");
  }

  /** Çizilen duruş hedefi yayla izler: evreler arası sıçrama olmaz, kulak ve kuyruk gövdeden geç gelir */
  pose(): SaiPose {
    return this.shown ?? this.target();
  }

  private follow(dt: number) {
    const to = this.target();
    if (!this.shown) {
      this.shown = to;
      return;
    }
    const now = this.shown;
    const near = (key: "head" | "ear" | "tail" | "stride" | "squashX" | "squashY" | "glow", rate: number) => mix(now[key], to[key], 1 - Math.exp(-dt * rate));
    this.shown = {
      ...to, head: near("head", 20), ear: near("ear", 11), tail: near("tail", 8), stride: near("stride", 12),
      squashX: near("squashX", 26), squashY: near("squashY", 26), glow: near("glow", 9),
    };
  }

  private target(): SaiPose {
    const p = smooth(this.progress);
    const breath = Math.sin(this.clock * 2.1) * 0.012;
    const pose: SaiPose = {
      head: Math.sin(this.clock * 1.3) * 1.6 + (this.phase === "walk" ? Math.sin(this.step * 2 + 0.6) * 1.5 : 0), ear: Math.sin(this.clock * 1.7) > 0.93 ? -10 : 0, tail: Math.sin(this.clock * 4) * 9,
      step: this.step, stride: 0, squashX: 1 - breath, squashY: 1 + breath,
      eye: (this.clock + 1) % 3.7 < 0.13 ? 0 : 1, glow: 0.12, smile: false,
    };
    switch (this.phase) {
      case "walk": return { ...pose, stride: 19 };
      case "notice": return { ...pose, head: mix(0, -9, p), ear: -16, eye: 1.15, glow: mix(0.12, 0.7, p) };
      case "crouch": return { ...pose, head: mix(-9, 15, p), ear: 14, squashX: 1 + 0.1 * p, squashY: 1 - 0.16 * p, eye: 1, glow: 0.8 };
      case "leap": return { ...pose, head: mix(15, PUSH_HEAD, p), ear: 20, step: 0.9, stride: 26 * p, squashX: 1 - 0.07 * (1 - p), squashY: 1 + 0.1 * (1 - p), eye: 1, glow: 0.9 };
      case "push": return { ...pose, head: PUSH_HEAD, ear: 12, step: 0.9 + Math.sin(this.clock * 16) * 0.35, stride: 26, eye: 1, glow: 1, smile: true };
      case "fall": return { ...pose, head: mix(PUSH_HEAD, 0, Math.min(1, this.t * 3)), ear: -24, step: 1.4, stride: 16, glow: 0.6, smile: true };
      case "land": return { ...pose, ear: 10, squashX: 1 + 0.13 * (1 - p), squashY: 1 - 0.19 * (1 - p), glow: 0.45, smile: true };
      // Çekilirken panik yok: iki adım geri, bakışı mumda, sonra yola devam
      case "yield": return { ...pose, head: mix(-9, 3, p), ear: -6, step: this.clock * 9, stride: this.progress < 0.3 ? 20 : 0, glow: 0.3 * (1 - p) };
      case "cheer": return { ...pose, head: Math.sin(this.progress * Math.PI) * -6, glow: mix(0.45, 0.12, p) };
    }
  }
}
