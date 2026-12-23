import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { hueFill, hueText, STATUS_HUES, type StatusHue } from "../palette";

const css = readFileSync(resolve(__dirname, "../../../app/theme.tokens.css"), "utf8");
const studioCss = readFileSync(resolve(__dirname, "../../../components/aether/studio.module.css"), "utf8");
const [defaults, highContrast] = css.split("@media (prefers-contrast: more)");

const TEXT_MIN = 4.5;
const SURFACES = ["well", "canvas", "panel", "raised", "overlay"];

function token(name: string, source = defaults): number[] {
  const match = source.match(new RegExp(`--fx-${name}:\\s*(\\d+) (\\d+) (\\d+)`));
  if (!match) throw new Error(`Missing token --fx-${name}`);
  return match.slice(1, 4).map(Number);
}

function hex(value: string): number[] {
  return [1, 3, 5].map((i) => parseInt(value.slice(i, i + 2), 16));
}

function luminance(rgb: number[]): number {
  const [r, g, b] = rgb.map((v) => {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: number[], b: number[]): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

describe("luminance hierarchy", () => {
  it("raises surfaces by luminance, one step per elevation", () => {
    const steps = SURFACES.map((name) => luminance(token(name)));
    expect(steps).toEqual([...steps].sort((a, b) => a - b));
    expect(new Set(steps).size).toBe(steps.length);
  });

  it("keeps the label tiers clearly apart", () => {
    const [ink, ink2, ink3, ink4] = ["ink", "ink-2", "ink-3", "ink-4"].map((n) => contrast(token(n), token("panel")));
    expect(ink / ink2).toBeGreaterThan(1.4);
    expect(ink2 / ink3).toBeGreaterThan(1.4);
    expect(ink3 / ink4).toBeGreaterThan(1.4);
  });

  it.each(SURFACES)("every informative label is readable on %s", (surface) => {
    for (const label of ["ink", "ink-2", "ink-3", "up", "down", "info", "warn"]) {
      expect(contrast(token(label), token(surface)), label).toBeGreaterThanOrEqual(TEXT_MIN);
    }
    expect(contrast(token("ink"), token(surface))).toBeGreaterThanOrEqual(7);
    expect(contrast(token("ink-2"), token(surface))).toBeGreaterThanOrEqual(7);
  });

  it.each(Object.entries(STATUS_HUES) as [string, StatusHue][])("%s text and solid fills are readable", (_, hue) => {
    for (const step of [200, 300, 400, 500, 600, 700]) {
      expect(contrast(hex(hueText(hue)[step]), token("raised")), `text ${step}`).toBeGreaterThanOrEqual(TEXT_MIN);
    }
    for (const step of [500, 600, 700]) {
      expect(contrast(hex("#F7F9FC"), hex(hueFill(hue)[step])), `fill ${step}`).toBeGreaterThanOrEqual(TEXT_MIN);
    }
  });

  it("uses the same status tones in CSS tokens and in the Tailwind palette", () => {
    for (const name of ["up", "down", "info", "warn"] as const) {
      expect(token(name)).toEqual(hex(STATUS_HUES[name].label));
    }
    expect(token("action")).toEqual(hex(STATUS_HUES.info.fill));
  });

  it("only brightens labels when the system asks for more contrast", () => {
    for (const label of ["ink", "ink-2", "ink-3", "ink-4"]) {
      expect(luminance(token(label, highContrast))).toBeGreaterThan(luminance(token(label)));
    }
  });

  it("keeps the light chart theme readable", () => {
    const light = studioCss.slice(studioCss.indexOf('.studio[data-theme="light"] {'));
    const value = (name: string) => hex(light.match(new RegExp(`--${name}:\\s*(#[0-9a-f]{6})`, "i"))![1]);
    for (const label of ["ink", "muted", "muted-2", "up", "down", "gold", "accent-cool"]) {
      expect(contrast(value(label), value("base")), label).toBeGreaterThanOrEqual(TEXT_MIN);
    }
  });
});
