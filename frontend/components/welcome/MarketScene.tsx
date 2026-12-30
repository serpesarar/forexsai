"use client";

/**
 * Ana sayfanın hareketli mumları, üç boyutlu. Eski sahnenin parçaları (kendi kendini çizen mumlar,
 * parlayan ortalama, olasılık konisi, tarama çizgisi, yükselen tozlar) aynı; artık derinlikleri var.
 * Fare bakış açısını, kaydırma kamerayı değiştirir; dokunmak fiyatı iter.
 * Ekranda değilken, sekme gizliyken ya da hareket durdurulmuşken çizmez.
 */

import { useEffect, useRef } from "react";
import { ema, facing, project, range, read, SampleMarket, type Camera, type Candle, type Point, type Reading } from "./market3d";

const GREEN = "22, 199, 132";
const RED = "234, 57, 67";
const CYAN = "34, 211, 238";
const PURPLE = "168, 85, 247";

const HALF = 0.35;
const GHOST_GAP = 5.5;
const INTRO_SECONDS = 1.9;

interface Props { still: boolean; onReading?: (reading: Reading) => void }

const ease = (t: number) => 1 - Math.pow(1 - Math.min(1, Math.max(0, t)), 3);

export function MarketScene({ still, onReading }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const stillRef = useRef(still);
  const wakeRef = useRef<() => void>(() => {});
  const readingRef = useRef(onReading);
  readingRef.current = onReading;

  useEffect(() => {
    stillRef.current = still;
    wakeRef.current();
  }, [still]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    const small = window.innerWidth < 768;
    const COUNT = small ? 22 : 46;
    const AHEAD = small ? 6 : 12;
    const VISIBLE = COUNT + AHEAD - (small ? 2 : 4);
    const GHOSTS = small ? 2 : 3;
    const dpr = Math.min(window.devicePixelRatio || 1, small ? 1.75 : 2);

    const market = new SampleMarket(COUNT, Math.random, 1.5);
    const ghosts = Array.from({ length: GHOSTS }, (_, i) => new SampleMarket(COUNT + 8, Math.random, 2.4 + i * 0.7, i * 2 + 1));
    const dust = Array.from({ length: small ? 22 : 54 }, () => ({
      x: Math.random(), y: Math.random(), r: 0.6 + Math.random() * 1.5, v: 0.03 + Math.random() * 0.07, a: 0.1 + Math.random() * 0.35, green: Math.random() > 0.35,
    }));

    let W = 0;
    let H = 0;
    let raf = 0;
    let last = 0;
    let time = 0;
    let onScreen = true;
    let [lo, hi] = range([...market.candles, market.live]);
    let burst = { age: 9, up: true };
    let yaw = 0;
    let lift = 0;
    const pointer = { x: 0, y: 0 };

    const resize = () => {
      W = canvas.clientWidth;
      H = canvas.clientHeight;
      canvas.width = Math.max(1, Math.round(W * dpr));
      canvas.height = Math.max(1, Math.round(H * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const line = (a: Point, b: Point) => {
      ctx.beginPath();
      ctx.moveTo(a[0], a[1]);
      ctx.lineTo(b[0], b[1]);
      ctx.stroke();
    };
    const poly = (...pts: Point[]) => {
      ctx.beginPath();
      pts.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
      ctx.closePath();
      ctx.fill();
    };

    const draw = () => {
      const chartH = Math.min(H * 0.42, W * 0.8) / (W / VISIBLE);
      const distance = VISIBLE * 0.95;
      const cam: Camera = {
        yaw, distance, pitch: 0.24 + lift * 0.62 - pointer.y * 0.05,
        focal: (W / VISIBLE) * distance, cx: W / 2, cy: H * (0.87 - lift * 0.12),
      };
      const P = (x: number, y: number, z: number) => project(cam, x, y, z);
      const slide = market.age;
      const xOf = (i: number) => i - slide - VISIBLE / 2 + 1;
      const yOf = (p: number) => ((p - lo) / (hi - lo)) * chartH;

      ctx.clearRect(0, 0, W, H);

      // Zemin: ufka giden ızgara, fiyatla birlikte akar
      const far = GHOST_GAP * (GHOSTS + 1.5);
      const span = VISIBLE * 0.95;
      ctx.lineWidth = 1;
      for (let z = -8; z <= far; z += 2.75) {
        ctx.strokeStyle = `rgba(${CYAN}, ${0.3 * (1 - (z + 8) / (far + 10))})`;
        line(P(-span, 0, z), P(span, 0, z));
      }
      ctx.strokeStyle = `rgba(${CYAN}, 0.12)`;
      for (let x = -Math.floor(span / 3) * 3; x <= span; x += 3) {
        line(P(x - ((slide + market.candles.length) % 3), 0, -8), P(x - ((slide + market.candles.length) % 3), 0, far));
      }

      // Arkadaki piyasalar: arkadan öne, sönük
      for (let g = GHOSTS - 1; g >= 0; g--) {
        const row = ghosts[g];
        const [glo, ghi] = range(row.candles);
        const z = GHOST_GAP * (g + 1);
        const alpha = (0.26 - g * 0.055) * ease(time / INTRO_SECONDS);
        row.candles.forEach((c, i) => {
          const x = i - row.age - (COUNT + 8) / 2;
          const y = (p: number) => ((p - glo) / (ghi - glo)) * chartH * 0.8;
          const rgb = c.c >= c.o ? GREEN : RED;
          const top = y(Math.max(c.o, c.c));
          const bottom = Math.min(y(Math.min(c.o, c.c)), top - 0.12);
          ctx.strokeStyle = `rgba(${rgb}, ${alpha})`;
          line(P(x, y(c.l), z), P(x, y(c.h), z));
          ctx.fillStyle = `rgba(${rgb}, ${alpha * 0.8})`;
          poly(P(x - HALF, top, z), P(x + HALF, top, z), P(x + HALF, bottom, z), P(x - HALF, bottom, z));
        });
      }

      const all = [...market.candles, market.live];
      const scanX = -VISIBLE / 2 + ((time * 0.11) % 1.25) * VISIBLE;

      const box = (c: Candle, i: number) => {
        const x = xOf(i);
        const live = i === all.length - 1;
        const grow = ease((time - (i / all.length) * 1.1) / 0.8);
        if (grow <= 0) return;
        const rgb = c.c >= c.o ? GREEN : RED;
        const near = Math.max(0, 1 - Math.abs(x - scanX) / 1.6);
        const alpha = Math.min(1, (0.52 + (i / all.length) * 0.48) * grow + near * 0.3);
        const top = yOf(Math.max(c.o, c.c)) * grow;
        const bottom = Math.min(yOf(Math.min(c.o, c.c)) * grow, top - 0.1);

        // Yerdeki yansıma
        const mirror = ctx.createLinearGradient(0, P(x, 0, 0)[1], 0, P(x, -chartH * 0.55, 0)[1]);
        mirror.addColorStop(0, `rgba(${rgb}, ${alpha * 0.2})`);
        mirror.addColorStop(1, `rgba(${rgb}, 0)`);
        ctx.fillStyle = mirror;
        poly(P(x - HALF, -bottom * 0.5, 0), P(x + HALF, -bottom * 0.5, 0), P(x + HALF, -top * 0.5, 0), P(x - HALF, -top * 0.5, 0));

        ctx.strokeStyle = `rgba(${rgb}, ${alpha})`;
        ctx.lineWidth = small ? 1.2 : 1.5;
        line(P(x, yOf(c.l) * grow, 0), P(x, bottom, 0));

        if (live || i > all.length - 6) {
          ctx.shadowBlur = live ? 26 : 12;
          ctx.shadowColor = `rgba(${rgb}, 0.7)`;
        }
        const f = [P(x - HALF, top, -HALF), P(x + HALF, top, -HALF), P(x + HALF, bottom, -HALF), P(x - HALF, bottom, -HALF)];
        const b = [P(x - HALF, top, HALF), P(x + HALF, top, HALF), P(x + HALF, bottom, HALF), P(x - HALF, bottom, HALF)];
        // Arkadakiler görünmesin diye önce zemin rengiyle doldur
        ctx.fillStyle = "#04060c";
        poly(f[0], f[1], f[2], f[3]);
        ctx.shadowBlur = 0;
        const face = (shade: number, ...pts: Point[]) => {
          if (!facing(pts[0], pts[1], pts[2])) return;
          ctx.fillStyle = "#04060c";
          poly(...pts);
          ctx.fillStyle = `rgba(${rgb}, ${alpha * shade})`;
          poly(...pts);
        };
        face(0.42, f[1], b[1], b[2], f[2]);
        face(0.42, b[0], f[0], f[3], b[3]);
        face(1, b[0], b[1], f[1], f[0]);
        face(0.78, f[0], f[1], f[2], f[3]);
        if (alpha > 0.55) {
          ctx.strokeStyle = `rgba(255, 255, 255, ${(alpha - 0.5) * 0.45})`;
          ctx.lineWidth = 1;
          line(f[0], f[1]);
        }
        ctx.strokeStyle = `rgba(${rgb}, ${alpha})`;
        ctx.lineWidth = small ? 1.2 : 1.5;
        line(P(x, top, 0), P(x, yOf(c.h) * grow, 0));
      };
      // Yan yüzler doğru örtüşsün: ortadan uzak olan önce
      all.map((c, i) => ({ c, i })).sort((a, b) => Math.abs(xOf(b.i)) - Math.abs(xOf(a.i))).forEach(({ c, i }) => box(c, i));

      const ready = ease((time - 1.3) / 0.9);
      if (ready > 0) {
        // Ortalama: yarı saydam şerit ve parlak kenarı
        const path = ema(all.map((c) => c.c), 10).map((v, i) => P(xOf(i), yOf(v), -0.7));
        const shown = Math.max(2, Math.floor(path.length * ready));
        for (const [width, alpha] of [[9, 0.1], [4.5, 0.2], [1.8, 0.95]]) {
          ctx.beginPath();
          path.slice(0, shown).forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
          ctx.strokeStyle = `rgba(${CYAN}, ${alpha * ready})`;
          ctx.lineWidth = width;
          ctx.lineJoin = "round";
          ctx.stroke();
        }

        // Olasılık konisi: iç içe üç ihtimal, uzaklaştıkça açılır
        const lx = xOf(all.length - 1);
        const ly = yOf(market.live.c);
        const start = P(lx, ly, 0);
        const reach = AHEAD - 1.5;
        const breathe = 1 + Math.sin(time * 1.1) * 0.14;
        for (const [k, alpha] of [[1, 0.09], [0.62, 0.11], [0.28, 0.16]]) {
          const s = chartH * 0.24 * k * breathe * ready;
          const up = P(lx + reach, ly + s, 0);
          const down = P(lx + reach, ly - s, 0);
          const fill = ctx.createLinearGradient(start[0], 0, up[0], 0);
          fill.addColorStop(0, `rgba(${CYAN}, ${alpha * 1.6})`);
          fill.addColorStop(1, `rgba(${PURPLE}, 0)`);
          ctx.fillStyle = fill;
          poly(start, up, down);
          if (k === 1) {
            ctx.setLineDash([6, 7]);
            ctx.lineDashOffset = -time * 26;
            ctx.lineWidth = 1.3;
            ctx.strokeStyle = `rgba(${GREEN}, 0.6)`;
            line(start, up);
            ctx.strokeStyle = `rgba(${RED}, 0.5)`;
            line(start, down);
            ctx.setLineDash([]);
          }
        }
        ctx.fillStyle = `rgba(${CYAN}, 0.2)`;
        ctx.beginPath();
        ctx.arc(start[0], start[1], 8 + Math.sin(time * 3.4) * 3, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "#e8fdff";
        ctx.beginPath();
        ctx.arc(start[0], start[1], 3, 0, Math.PI * 2);
        ctx.fill();
      }

      // Mum kapanınca yerde açılan altıgen halka
      if (burst.age < 1.3) {
        const t = burst.age / 1.3;
        ctx.strokeStyle = `rgba(${burst.up ? GREEN : RED}, ${(1 - t) * 0.75})`;
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        for (let k = 0; k <= 6; k++) {
          const a = (k / 6) * Math.PI * 2;
          const p = P(xOf(all.length - 2) + Math.cos(a) * ease(t) * 6, 0, Math.sin(a) * ease(t) * 6);
          if (k) ctx.lineTo(p[0], p[1]); else ctx.moveTo(p[0], p[1]);
        }
        ctx.stroke();
      }

      // Tarama düzlemi
      const s = [P(scanX, chartH * 1.1, -3), P(scanX, chartH * 1.1, 3), P(scanX, 0, 3), P(scanX, 0, -3)];
      ctx.fillStyle = `rgba(${CYAN}, 0.05)`;
      poly(s[0], s[1], s[2], s[3]);
      ctx.strokeStyle = `rgba(${CYAN}, 0.3)`;
      ctx.lineWidth = 1;
      line(s[0], s[3]);

      for (const d of dust) {
        ctx.fillStyle = `rgba(${d.green ? GREEN : CYAN}, ${d.a})`;
        ctx.beginPath();
        ctx.arc(d.x * W, d.y * H, d.r, 0, Math.PI * 2);
        ctx.fill();
      }
    };

    const advance = (dt: number) => {
      time += dt;
      burst.age += dt;
      if (market.step(dt)) {
        const closed = market.candles[market.candles.length - 1];
        burst = { age: 0, up: closed.c >= closed.o };
        readingRef.current?.(read(market.candles));
      }
      ghosts.forEach((g) => g.step(dt));
      for (const d of dust) {
        d.y -= d.v * dt;
        if (d.y < -0.02) Object.assign(d, { y: 1.02, x: Math.random() });
      }
      // Ölçek ve kamera hedefe yumuşak gider, sıçramaz
      const [tlo, thi] = range([...market.candles, market.live]);
      const k = 1 - Math.exp(-dt * 3);
      lo += (tlo - lo) * k;
      hi += (thi - hi) * k;
      const scrolled = Math.min(1, Math.max(0, window.scrollY / (H || 1)));
      yaw += (-0.3 + pointer.x * 0.24 + scrolled * 0.55 + Math.sin(time * 0.16) * 0.05 - yaw) * k;
      lift += (scrolled - lift) * k;
    };

    const loop = (now: number) => {
      raf = 0;
      if (stillRef.current || !onScreen || document.hidden) return;
      advance(Math.min(0.05, (now - last) / 1000));
      last = now;
      draw();
      raf = requestAnimationFrame(loop);
    };

    const wake = () => {
      if (stillRef.current) {
        // Hareket istemeyen, çizimi bitmiş tek kare görür
        time = Math.max(time, INTRO_SECONDS + 2);
        yaw = yaw || -0.3;
        draw();
        return;
      }
      if (raf) return;
      last = performance.now();
      raf = requestAnimationFrame(loop);
    };
    wakeRef.current = wake;

    const onPointer = (e: PointerEvent) => {
      if (e.pointerType !== "mouse") return;
      pointer.x = (e.clientX / window.innerWidth) * 2 - 1;
      pointer.y = (e.clientY / window.innerHeight) * 2 - 1;
    };
    const onPress = (e: MouseEvent) => {
      const r = canvas.getBoundingClientRect();
      market.nudge(e.clientY - r.top < r.height * 0.6 ? 1 : -1);
    };

    resize();
    readingRef.current?.(read(market.candles));
    wake();

    const sizes = new ResizeObserver(() => { resize(); draw(); });
    sizes.observe(canvas);
    const seen = new IntersectionObserver(([entry]) => { onScreen = entry.isIntersecting; wake(); });
    seen.observe(canvas);
    const host = canvas.parentElement;
    window.addEventListener("pointermove", onPointer, { passive: true });
    document.addEventListener("visibilitychange", wake);
    host?.addEventListener("click", onPress);
    return () => {
      cancelAnimationFrame(raf);
      sizes.disconnect();
      seen.disconnect();
      window.removeEventListener("pointermove", onPointer);
      document.removeEventListener("visibilitychange", wake);
      host?.removeEventListener("click", onPress);
    };
  }, []);

  return <canvas ref={canvasRef} className="absolute inset-0 h-full w-full" aria-hidden />;
}
