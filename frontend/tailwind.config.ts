import type { Config } from "tailwindcss";

// LedgerAI Friendly Shop Assistant Design System Tokens
const config: Config = {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Brand & Semantic Palette
        primary: "#253185",
        "on-primary": "#FFFFFF",
        "primary-container": "#1A2364",
        "on-primary-container": "#E9ECF9",
        "primary-fixed": "#E9ECF9",
        "primary-fixed-dim": "#C2CBEE",
        "on-primary-fixed": "#161E54",
        "on-primary-fixed-variant": "#253185",
        "inverse-primary": "#C2CBEE",

        marigold: "#F59E0B",
        "marigold-deep": "#B45309",
        "marigold-soft": "#FEF3C7",

        money: "#15803D",
        "money-soft": "#DCFCE7",
        "money-border": "#86EFAC",

        coral: "#E11D48",
        "coral-deep": "#BE123C",
        "coral-soft": "#FFE4E6",
        "coral-border": "#FDA4AF",

        secondary: "#BE123C",
        "on-secondary": "#FFFFFF",
        "secondary-container": "#FEF3C7",
        "on-secondary-container": "#B45309",
        "secondary-fixed": "#FFE4E6",
        "secondary-fixed-dim": "#FDA4AF",
        "on-secondary-fixed": "#881337",
        "on-secondary-fixed-variant": "#BE123C",

        tertiary: "#B45309",
        "on-tertiary": "#FFFFFF",
        "tertiary-container": "#BE123C",
        "on-tertiary-container": "#FFE4E6",
        "tertiary-fixed": "#FEF3C7",
        "tertiary-fixed-dim": "#FCD34D",
        "on-tertiary-fixed": "#78350F",
        "on-tertiary-fixed-variant": "#B45309",

        error: "#E11D48",
        "on-error": "#FFFFFF",
        "error-container": "#FFE4E6",
        "on-error-container": "#BE123C",

        // Warm Cream Surfaces
        background: "#FDF8EE",
        "on-background": "#1E1B18",
        surface: "#FDF8EE",
        "surface-bright": "#FDF8EE",
        "surface-dim": "#E6DDD0",
        "surface-variant": "#F5ECD9",
        "surface-tint": "#253185",
        "surface-container-lowest": "#FFFFFF",
        "surface-container-low": "#FBF4E4",
        "surface-container": "#F5ECD9",
        "surface-container-high": "#EFE4CE",
        "surface-container-highest": "#E6DDD0",
        "on-surface": "#1E1B18",
        "on-surface-variant": "#645C52",
        "inverse-surface": "#292420",
        "inverse-on-surface": "#FDF8EE",
        outline: "#645C52",
        "outline-variant": "#E6DDD0",
      },
      fontFamily: {
        sans: [
          "Plus Jakarta Sans",
          "Noto Sans Devanagari",
          "Noto Sans Tamil",
          "Noto Sans Telugu",
          "Noto Sans Kannada",
          "Noto Sans Bengali",
          "system-ui",
          "sans-serif",
        ],
      },
      fontSize: {
        "display-currency": ["32px", { lineHeight: "40px", letterSpacing: "-0.02em", fontWeight: "700" }],
        "display-currency-mobile": ["28px", { lineHeight: "36px", letterSpacing: "-0.02em", fontWeight: "700" }],
        "headline-lg": ["24px", { lineHeight: "32px", letterSpacing: "-0.01em", fontWeight: "700" }],
        "headline-md": ["20px", { lineHeight: "28px", fontWeight: "600" }],
        "body-lg": ["18px", { lineHeight: "26px", fontWeight: "500" }],
        "body-md": ["16px", { lineHeight: "24px", fontWeight: "400" }],
        "bilingual-primary": ["16px", { lineHeight: "22px", fontWeight: "600" }],
        "label-md": ["14px", { lineHeight: "20px", fontWeight: "600" }],
        caption: ["12px", { lineHeight: "16px", fontWeight: "500" }],
        "bilingual-sub": ["12px", { lineHeight: "16px", fontWeight: "400" }],
      },
      spacing: {
        "space-xs": "0.25rem",
        "space-sm": "0.5rem",
        gutter: "1rem",
        "space-md": "1rem",
        "space-lg": "1.25rem",
        margin: "1.5rem",
        "space-xl": "2rem",
      },
      borderRadius: {
        DEFAULT: "0.25rem",
        lg: "1rem",
        xl: "1.25rem",
        card: "1.25rem",
        sheet: "1.75rem",
        full: "9999px",
      },
    },
  },
  plugins: [],
};

export default config;
