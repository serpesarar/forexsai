import type { Config } from "tailwindcss";

const GRAPHITE = {
  50: "#F4F6FA",
  100: "#E9ECF2",
  200: "#D9DEE7",
  300: "#C0C7D3",
  400: "#9CA4B3",
  500: "#7F8797",
  600: "#4C5362",
  700: "#30353F",
  800: "#1D2129",
  900: "#15181E",
  950: "#0E1015",
};
const GRAPHITE_TEXT = { 200: "#E3E7EE", 300: "#CDD3DD", 400: "#A6AEBB", 500: "#858D9C", 600: "#747C8B", 700: "#6A7281", 800: "#5E6675" };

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
        // Calm Contrast roles (values live in app/theme.tokens.css)
        canvas: "rgb(var(--fx-canvas) / <alpha-value>)",
        panel: "rgb(var(--fx-panel) / <alpha-value>)",
        raised: "rgb(var(--fx-raised) / <alpha-value>)",
        ink: {
          DEFAULT: "rgb(var(--fx-ink) / <alpha-value>)",
          2: "rgb(var(--fx-ink-2) / <alpha-value>)",
          3: "rgb(var(--fx-ink-3) / <alpha-value>)",
        },
        up: "rgb(var(--fx-up) / <alpha-value>)",
        down: "rgb(var(--fx-down) / <alpha-value>)",
        info: "rgb(var(--fx-info) / <alpha-value>)",
        warn: "rgb(var(--fx-warn) / <alpha-value>)",
        // Every neutral family resolves to one graphite ramp so pages stop drifting between blue, grey and black.
        gray: GRAPHITE,
        slate: GRAPHITE,
        zinc: GRAPHITE,
        neutral: GRAPHITE,
        background: "rgb(var(--fx-canvas) / <alpha-value>)",
        card: "var(--bg-card)",
        accent: "var(--accent)",
        success: "var(--success)",
        danger: "var(--danger)",
        textPrimary: "var(--text-primary)",
        textSecondary: "var(--text-secondary)",
      },
      // Text needs its own steps: brighter than the same step used as a surface, and no pure white glare.
      textColor: {
        white: "#F7F9FC",
        gray: GRAPHITE_TEXT,
        slate: GRAPHITE_TEXT,
        zinc: GRAPHITE_TEXT,
        neutral: GRAPHITE_TEXT,
      },
      backgroundColor: {
        black: "#0B0D11",
      },
      boxShadow: {
        glass: "0 18px 35px rgba(0, 0, 0, 0.5), 0 0 15px rgba(79, 140, 255, 0.03)",
        "glow-sm": "0 0 15px rgba(79, 140, 255, 0.15)",
        "glow-md": "0 0 30px rgba(79, 140, 255, 0.2)",
        "glow-lg": "0 0 50px rgba(79, 140, 255, 0.25)",
        "glow-success": "0 0 30px rgba(22, 199, 132, 0.2)",
        "glow-danger": "0 0 30px rgba(234, 57, 67, 0.2)",
        "glow-warning": "0 0 30px rgba(245, 166, 35, 0.2)",
        "neon": "0 0 5px rgba(79, 140, 255, 0.2), 0 0 20px rgba(79, 140, 255, 0.1)",
        "neon-pink": "0 0 5px rgba(234, 57, 67, 0.2), 0 0 20px rgba(234, 57, 67, 0.1)",
        "card-hover": "0 25px 50px -12px rgba(0, 0, 0, 0.6), 0 0 30px rgba(79, 140, 255, 0.1)",
      },
      backdropBlur: {
        glass: "10px",
        xs: "2px",
      },
      fontFamily: {
        sans: ["var(--font-inter)", "Inter", "system-ui", "sans-serif"],
        mono: ["var(--font-jetbrains-mono)", "JetBrains Mono", "ui-monospace", "SFMono-Regular"],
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
          "0%, 100%": { opacity: "1", filter: "brightness(1)" },
          "50%": { opacity: "0.8", filter: "brightness(1.2)" },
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
