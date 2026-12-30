"use client";

import { useEffect, useRef } from "react";

const LINK = 120;
const FRAME_MS = 50;

/** Sayfanın arkasındaki yıldızlar. Yakın duranlar ince çizgilerle birleşir, kaydırdıkça ağır ağır kayar. */
export function Starfield({ still }: { still: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    let W = 0;
    let H = 0;
    let stars: { x: number; y: number; r: number; a: number; s: number }[] = [];

    const draw = (now: number) => {
      ctx.clearRect(0, 0, W, H);
      const drift = window.scrollY * 0.06;
      const placed = stars.map((s) => ({ ...s, y: (((s.y - drift * s.r) % H) + H) % H }));
      ctx.lineWidth = 0.6;
      placed.forEach((a, i) => {
        for (let j = i + 1; j < placed.length; j++) {
          const d = Math.hypot(a.x - placed[j].x, a.y - placed[j].y);
          if (d > LINK) continue;
          ctx.strokeStyle = `rgba(120, 170, 230, ${(1 - d / LINK) * 0.16})`;
          ctx.beginPath();
          ctx.moveTo(a.x, a.y);
          ctx.lineTo(placed[j].x, placed[j].y);
          ctx.stroke();
        }
        ctx.fillStyle = `rgba(225, 238, 255, ${a.a * (0.65 + 0.35 * Math.sin((now / 1000) * a.s + a.x))})`;
        ctx.beginPath();
        ctx.arc(a.x, a.y, a.r, 0, Math.PI * 2);
        ctx.fill();
      });
    };

    const resize = () => {
      // Telefonda adres çubuğu açılıp kapanınca yıldızlar yeniden dağılmasın
      if (canvas.clientWidth === W && Math.abs(canvas.clientHeight - H) < 120) return;
      W = canvas.clientWidth;
      H = canvas.clientHeight;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = W * dpr;
      canvas.height = H * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      stars = Array.from({ length: Math.min(110, Math.round((W * H) / 11000)) }, () => ({
        x: Math.random() * W, y: Math.random() * H, r: 0.4 + Math.random() * 1.1, a: 0.25 + Math.random() * 0.6, s: 0.4 + Math.random() * 1.6,
      }));
      draw(0);
    };
    resize();
    window.addEventListener("resize", resize);
    const timer = still ? undefined : setInterval(() => !document.hidden && draw(performance.now()), FRAME_MS);
    return () => {
      clearInterval(timer);
      window.removeEventListener("resize", resize);
    };
  }, [still]);

  return <canvas ref={ref} className="pointer-events-none fixed inset-0 h-full w-full" aria-hidden />;
}
