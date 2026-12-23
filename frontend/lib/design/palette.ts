/**
 * Luminance hierarchy: the only place where status hues are defined.
 *
 * Neutral roles (surfaces, labels, separators) live in app/theme.tokens.css as --fx-* triplets.
 * Contrast of every pair is enforced by lib/design/__tests__/contrast.test.ts.
 */
type Rgb = [number, number, number];

function toRgb(hex: string): Rgb {
  return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)) as Rgb;
}

/** Linear blend of two hex colors; amount 0 keeps `from`, 1 gives `to`. */
export function mix(from: string, to: string, amount: number): string {
  const a = toRgb(from);
  const b = toRgb(to);
  return `#${a.map((v, i) => Math.round(v + (b[i] - v) * amount).toString(16).padStart(2, "0")).join("")}`;
}

const LIGHT = "#FFFFFF";
const DARK = "#0A0C10";

export interface StatusHue {
  /** Bright enough to read as text on every surface */
  label: string;
  /** Dark enough to carry white text as a solid button or badge */
  fill: string;
}

export const STATUS_HUES = {
  up: { label: "#2ED49A", fill: "#12825C" },
  down: { label: "#FF6B7A", fill: "#C93546" },
  warn: { label: "#F0B44C", fill: "#8F640F" },
  info: { label: "#6EA0FF", fill: "#2F69DB" },
  violet: { label: "#A78BFA", fill: "#7A52E0" },
  indigo: { label: "#93A1FF", fill: "#5661DE" },
  cyan: { label: "#4CCDE0", fill: "#0B7C90" },
  orange: { label: "#F79A5B", fill: "#B9520D" },
} satisfies Record<string, StatusHue>;

/** Borders, gradients, rings and tints. */
export function hueRamp({ label, fill }: StatusHue): Record<number, string> {
  return {
    50: mix(label, LIGHT, 0.9),
    100: mix(label, LIGHT, 0.8),
    200: mix(label, LIGHT, 0.6),
    300: mix(label, LIGHT, 0.35),
    400: label,
    500: mix(label, fill, 0.35),
    600: fill,
    700: mix(fill, DARK, 0.25),
    800: mix(fill, DARK, 0.5),
    900: mix(fill, DARK, 0.7),
    950: mix(fill, DARK, 0.84),
  };
}

/** Status text never goes below the readable label tone, whichever step a component asks for. */
export function hueText(hue: StatusHue): Record<number, string> {
  const dim = mix(hue.label, DARK, 0.1);
  return { ...hueRamp(hue), 400: hue.label, 500: hue.label, 600: dim, 700: dim };
}

/** Solid fills from 500 down are dark enough for white text. */
export function hueFill(hue: StatusHue): Record<number, string> {
  return { ...hueRamp(hue), 500: hue.fill, 600: mix(hue.fill, DARK, 0.1) };
}

/** Which Tailwind families express which meaning. */
export const HUE_FAMILIES: Record<string, StatusHue> = {
  green: STATUS_HUES.up,
  emerald: STATUS_HUES.up,
  red: STATUS_HUES.down,
  rose: STATUS_HUES.down,
  amber: STATUS_HUES.warn,
  yellow: STATUS_HUES.warn,
  blue: STATUS_HUES.info,
  indigo: STATUS_HUES.indigo,
  purple: STATUS_HUES.violet,
  violet: STATUS_HUES.violet,
  cyan: STATUS_HUES.cyan,
  orange: STATUS_HUES.orange,
};

export function mapFamilies(build: (hue: StatusHue) => Record<number, string>): Record<string, Record<number, string>> {
  return Object.fromEntries(Object.entries(HUE_FAMILIES).map(([family, hue]) => [family, build(hue)]));
}
