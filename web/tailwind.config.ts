import type { Config } from "tailwindcss";

/** Colours come from the paperwork the product is about: carbon-copy blue, canary copies, customs stamps. */
export default {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: "#EDF1F6", surface: "#FFFFFF", "surface-sunken": "#F6F8FB",
        ink: "#0E1B2E", "ink-soft": "#1B2C46", muted: "#53627A", rule: "#D5DDE7", "rule-strong": "#AEBBCB",
        canary: "#FFD83D", "canary-tint": "#FFF6CF",
        customs: "#2142AB", "customs-deep": "#17307F", "customs-tint": "#E7ECFA",
        go: "#0B7A47", "go-tint": "#E2F4EA", hold: "#9A5B00", "hold-tint": "#FFF1D6", stop: "#BE2A1D", "stop-tint": "#FCE8E5",
      },
      fontFamily: { sans: ['"Archivo Variable"', "system-ui", "sans-serif"] },
      borderRadius: { sm: "2px", DEFAULT: "3px", md: "4px", lg: "6px" },
      boxShadow: { sm: "0 1px 2px rgba(14, 27, 46, .07)", md: "0 4px 14px rgba(14, 27, 46, .12)", lg: "0 18px 40px rgba(14, 27, 46, .2)" },
    },
  },
  plugins: [],
} satisfies Config;
