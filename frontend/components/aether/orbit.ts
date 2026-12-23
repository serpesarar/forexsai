import type { AetherCandle, NewsMarkerItem } from "./types";

// Nodes run clockwise, newest first. Limit the ring to eight hit targets.
// Every item, including older news, is still present on the timeline.
export function orbitPoint(index: number, count: number) {
  const angle = -Math.PI / 2 + (index * 2 * Math.PI) / Math.max(1, count);
  return { x: 98 + Math.cos(angle) * 77, y: 82 + Math.sin(angle) * 63 };
}

export function linkedIndex(item: NewsMarkerItem, candles: AetherCandle[]) {
  const i = item.candle_index;
  return item.affects_current && Number.isInteger(i) && i !== null && i >= 0 && i < candles.length ? i : null;
}

export function newsWindow(item: NewsMarkerItem, candles: AetherCandle[]) {
  const i = linkedIndex(item, candles);
  if (i === null) return null;
  const start = Math.max(0, i - 6);
  return { bars: candles.slice(start, i + 7), focus: i - start };
}

export function drawOrbit(c: CanvasRenderingContext2D, light: boolean, tone?: NewsMarkerItem["news_tone"]) {
  const tau = Math.PI * 2;
  const coral =
    tone === "positive"
      ? light
        ? "#00744e"
        : "#55dcaa"
      : tone === "neutral"
        ? light
          ? "#52525a"
          : "#c2c2ce"
        : light
          ? "#bd2831"
          : "#ff7068";
  const slate = light ? "#77777f" : "#aeacb1";
  const silver = light ? "#45454c" : "#ebe7e5";
  c.save();
  c.clearRect(0, 0, 196, 164);
  c.translate(98, 82);
  const dot = (x: number, y: number, r: number, color: string, opacity: number) => {
    c.globalAlpha = opacity;
    c.fillStyle = color;
    c.beginPath();
    c.arc(x, y, r, 0, tau);
    c.fill();
  };
  const glow = (x: number, y: number, r: number, color: string, opacity: number) => {
    const grad = c.createRadialGradient(x, y, 0, x, y, r);
    grad.addColorStop(0, color);
    grad.addColorStop(1, color + "00");
    c.globalAlpha = opacity;
    c.fillStyle = grad;
    c.fillRect(x - r, y - r, 2 * r, 2 * r);
  };
  const arc = (
    rx: number,
    ry: number,
    tilt: number,
    start: number,
    angle: number,
    color: string,
    opacity: number,
    width: number,
  ) => {
    c.globalAlpha = opacity;
    c.strokeStyle = color;
    c.lineWidth = width;
    c.beginPath();
    c.ellipse(0, 0, rx, ry, tilt, start, start + angle);
    c.stroke();
  };
  glow(1, 4, 81, slate, 0.1);
  glow(-22, -13, 45, coral, 0.16);
  glow(29, 12, 47, silver, 0.09);
  for (let i = 0; i < 144; i++) {
    const a = (i * tau) / 144;
    const r = i % 6 === 0 ? 4 : 1.7;
    c.strokeStyle = i % 6 === 0 ? coral : slate;
    c.globalAlpha = i % 6 === 0 ? 0.64 : 0.48;
    c.lineWidth = 0.72;
    c.beginPath();
    c.moveTo(83 * Math.cos(a), 69 * Math.sin(a));
    c.lineTo((83 + r) * Math.cos(a), (69 + r) * Math.sin(a));
    c.stroke();
  }
  arc(77, 63, 0, 0, tau, slate, 0.62, 0.75);
  arc(76, 62, 0, -2.9, 0.83, coral, 0.92, 1.35);
  arc(77, 63, 0, 0.22, 0.88, silver, 0.95, 1.45);
  arc(51, 51, 0, 0.3, tau, slate, 0.56, 0.7);
  // Spherical particle lattice with an inclined, rippling equator.
  for (let j = 0; j < 41; j++) {
    const lat = ((j - 20) * Math.PI) / 42;
    const steps = Math.ceil(82 * Math.cos(lat));
    for (let i = 0; i < steps; i++) {
      const lon = (i * tau) / steps + 0.11 * j;
      const x = Math.cos(lat) * Math.cos(lon);
      const z = Math.cos(lat) * Math.sin(lon);
      const y = Math.sin(lat);
      const u = x * 0.91 + y * 0.41;
      const v = y * 0.91 - x * 0.41;
      dot(
        49 * u,
        49 * v,
        0.38 + 0.32 * (z + 1),
        u < -0.12 ? coral : u > 0.24 ? silver : slate,
        0.17 + 0.55 * Math.abs(z),
      );
    }
  }
  const band = c.createLinearGradient(-60, 0, 60, 0);
  band.addColorStop(0, coral);
  band.addColorStop(
    0.35,
    light ? slate : tone === "positive" ? "#bcffde" : tone === "neutral" ? "#dddddf" : "#ffc4bb",
  );
  band.addColorStop(0.6, slate);
  band.addColorStop(1, silver);
  for (let i = 0; i <= 28; i++) {
    const phase = (i - 14) / 14;
    c.beginPath();
    for (let j = 0; j <= 112; j++) {
      const t = j / 112,
        a = t * tau;
      const x = (t - 0.5) * 145;
      const y = 11 * Math.sin(1.67 * a + phase * 1.2) + Math.sin(a * 0.5) * phase * 19 - x * 0.31;
      if (j === 0) c.moveTo(x, y);
      else c.lineTo(x, y);
    }
    c.strokeStyle = band;
    c.globalAlpha = 0.22 + 0.5 * Math.pow(Math.abs(phase), 6);
    c.lineWidth = i % 7 === 0 ? 1 : 0.48;
    c.stroke();
  }
  c.globalCompositeOperation = "source-over";
  arc(82, 24, -0.39, 0.18, 2.94, coral, 0.84, 0.8);
  arc(82, 24, -0.39, 3.11, 3.15, silver, 0.5, 0.6);
  arc(69, 31, 0.73, 0.5, 3.4, silver, 0.38, 0.6);
  for (let k = 0; k < 82; k++) {
    const a = k * 2.39996,
      r = 55 + 18 * Math.sin(k * 4.73) ** 2;
    dot(r * Math.cos(a), r * Math.sin(a), 0.65, k % 2 ? coral : silver, 0.3 + 0.35 * Math.cos(5 * k) ** 2);
  }
  glow(-37, 32, 13, coral, 0.8);
  dot(-37, 32, 1.55, "#ffffff", 1);
  glow(47, -36, 10, silver, 0.82);
  dot(47, -36, 1.3, "#ffffff", 1);
  c.restore();
}
