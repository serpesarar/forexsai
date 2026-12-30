import type { Config } from "tailwindcss";

import { hueFill, hueRamp, hueText, mapFamilies } from "./lib/design/palette";

const role = (name: string) => `rgb(var(--fx-${name}) / <alpha-value>)`;

// Neutral surfaces and lines: the dark steps are the elevation tokens themselves.
const FIG = {
  50: "#F4F8FF",
  100: "#E4EAF6",
  200: "#CED8EA",
  300: "#B8C2D4",
  400: "#929EB4",
  500: "#76829A",
  600: "#404A64",
  700: "#2E3850",
  800: role("raised"),
  900: role("panel"),
  950: role("canvas"),
};
// Neutral text collapses onto the label tiers, so brightness always means priority. ink-4 must be asked for by name.
const LABELS = {
  50: role("ink"),
  100: role("ink"),
  200: role("ink"),
  300: "#D0D9EA",
  400: role("ink-2"),
  500: role("ink-3"),
  600: role("ink-3"),
  700: role("ink-3"),
  800: role("ink-3"),
};
const NEUTRALS = ["gray", "slate", "zinc", "neutral"];
const neutrals = <T,>(ramp: T) => Object.fromEntries(NEUTRALS.map((name) => [name, ramp]));

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    screens: {
      // Custom three-tier breakpoint system for ForexSAI
      // mobile  : <  768px  (no prefix)
      // tablet  : >= 768px  (tablet: / md:)
      // desktop : >= 1280px (desktop: / xl:)
      sm: "640px",
      md: "768px",
      tablet: "768px",
      lg: "1024px",
      xl: "1280px",
      desktop: "1280px",
      "2xl": "1536px",
    },
    extend: {
      colors: {
        // Luminance hierarchy roles (values live in app/theme.tokens.css)
        well: role("well"),
        canvas: role("canvas"),
        panel: role("panel"),
        raised: role("raised"),
        overlay: role("overlay"),
        ink: { DEFAULT: role("ink"), 2: role("ink-2"), 3: role("ink-3"), 4: role("ink-4") },
        line: role("line"),
        up: role("up"),
        down: role("down"),
        info: role("info"),
        warn: role("warn"),
        brand: role("brand"),
        action: role("action"),
        // One fig ramp and one tone per meaning, so pages stop drifting between shades.
        ...neutrals(FIG),
        ...mapFamilies(hueRamp),
        background: "rgb(var(--fx-canvas) / <alpha-value>)",
        card: "var(--bg-card)",
        accent: "var(--accent)",
        success: "var(--success)",
        danger: "var(--danger)",
        textPrimary: "var(--text-primary)",
        textSecondary: "var(--text-secondary)",
      },
      textColor: {
        white: "#F4F8FF",
        ...neutrals(LABELS),
        ...mapFamilies(hueText),
      },
      placeholderColor: neutrals(LABELS),
      backgroundColor: {
        black: role("well"),
        ...mapFamilies(hueFill),
      },
      // White hairlines read as noise once surfaces differ in tone; the token is cooler and dimmer.
      borderColor: { white: role("line") },
      divideColor: { white: role("line") },
      // Emphasis comes from tone, not from colored glow. The legacy glow names stay valid.
      boxShadow: {
        "elev-1": "var(--shadow-elev-1)",
        "elev-2": "var(--shadow-elev-2)",
        "elev-3": "var(--shadow-elev-3)",
        glass: "var(--shadow-elev-2)",
        "card-hover": "var(--shadow-elev-2)",
        "glow-sm": "var(--shadow-elev-1)",
        "glow-md": "var(--shadow-elev-2)",
        "glow-lg": "var(--shadow-elev-2)",
        "glow-success": "var(--glow-positive)",
        "glow-danger": "var(--glow-negative)",
        "glow-warning": "var(--shadow-elev-1)",
        neon: "var(--glow-info)",
        "neon-pink": "var(--glow-negative)",
      },
      backdropBlur: {
        glass: "10px",
        xs: "2px",
      },
      fontFamily: {
        sans: ["var(--font-body)", "Figtree", "system-ui", "sans-serif"],
        display: ["var(--font-display)", "Gabarito", "var(--font-body)", "system-ui", "sans-serif"],
        // Rakamlar hizalı kalsın diye eşit genişlikte; terminal yazı tipi yok.
        mono: [["var(--font-body)", "Figtree", "system-ui", "sans-serif"].join(","), { fontFeatureSettings: '"tnum"' }],
      },
      animation: {
        "gradient-x": "gradient-x 15s ease infinite",
        "gradient-y": "gradient-y 15s ease infinite",
        "gradient-xy": "gradient-xy 15s ease infinite",
        "pulse-slow": "pulse 4s cubic-bezier(0.4, 0, 0.6, 1) infinite",
        "shimmer": "shimmer 2s linear infinite",
        "float": "float 6s ease-in-out infinite",
        "glow-pulse": "glow-pulse 2s ease-in-out infinite",
        "slide-up": "slide-up 0.5s ease-out",
        "slide-down": "slide-down 0.5s ease-out",
        "fade-in": "fade-in 0.5s ease-out",
        "scale-in": "scale-in 0.3s ease-out",
        "spin-slow": "spin 8s linear infinite",
        "bounce-slow": "bounce 3s infinite",
      },
      keyframes: {
        "gradient-x": {
          "0%, 100%": { "background-position": "0% 50%" },
          "50%": { "background-position": "100% 50%" },
        },
        "gradient-y": {
          "0%, 100%": { "background-position": "50% 0%" },
          "50%": { "background-position": "50% 100%" },
        },
        "gradient-xy": {
          "0%, 100%": { "background-position": "0% 0%" },
          "25%": { "background-position": "100% 0%" },
          "50%": { "background-position": "100% 100%" },
          "75%": { "background-position": "0% 100%" },
        },
        "shimmer": {
          "0%": { transform: "translateX(-100%)" },
          "100%": { transform: "translateX(100%)" },
        },
        "float": {
          "0%, 100%": { transform: "translateY(0)" },
          "50%": { transform: "translateY(-10px)" },
        },
        "glow-pulse": {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.85" },
        },
        // Status dots breathe instead of blinking: the eye is not pulled away from the numbers
        pulse: {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.6" },
        },
        "slide-up": {
          "0%": { transform: "translateY(20px)", opacity: "0" },
          "100%": { transform: "translateY(0)", opacity: "1" },
        },
        "slide-down": {
          "0%": { transform: "translateY(-20px)", opacity: "0" },
          "100%": { transform: "translateY(0)", opacity: "1" },
        },
        "fade-in": {
          "0%": { opacity: "0" },
          "100%": { opacity: "1" },
        },
        "scale-in": {
          "0%": { transform: "scale(0.95)", opacity: "0" },
          "100%": { transform: "scale(1)", opacity: "1" },
        },
      },
      backgroundImage: {
        "gradient-radial": "radial-gradient(var(--tw-gradient-stops))",
        "gradient-conic": "conic-gradient(from 180deg at 50% 50%, var(--tw-gradient-stops))",
        "mesh-gradient": "linear-gradient(135deg, rgba(79, 140, 255, 0.06) 0%, rgba(79, 140, 255, 0.06) 50%, rgba(22, 199, 132, 0.04) 100%)",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};

export default config;
